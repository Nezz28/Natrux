"""Capture d'écran sous Wayland par le partage d'écran PipeWire (même méthode qu'OBS / Discord).

Fonctionnement :
1. le portail xdg-desktop-portal (ScreenCast) ouvre une fenêtre « Partager l'écran » ;
   l'autorisation est mémorisée (jeton de restauration), on ne la redemande pas ensuite ;
2. le portail donne un flux PipeWire, lu en continu par GStreamer (pipewiresrc → appsink) ;
3. grab() renvoie instantanément la dernière image reçue.

Paquets nécessaires (noms de Fedora, voir distro.py) : python3-gobject, gstreamer1-plugins-base, pipewire-gstreamer.
"""
import os
import secrets
import threading
import time

from PIL import Image

from .distro import install_hint

LABEL = "pipewire (Wayland)"

PORTAL = "org.freedesktop.portal.Desktop"
PORTAL_PATH = "/org/freedesktop/portal/desktop"
SCREENCAST = "org.freedesktop.portal.ScreenCast"
REQUEST = "org.freedesktop.portal.Request"

SOURCE_MONITOR = 1
CURSOR_HIDDEN = 1
PERSIST_UNTIL_REVOKED = 2

_deps = None          # (ok: bool, message: str)


def _token_file():
    from core import config
    return os.path.join(config.SETTINGS_DIR, "pipewire_token.txt")


def deps():
    """Vérifie (une fois) que GStreamer, PyGObject et pipewiresrc sont installés."""
    global _deps
    if _deps is None:
        try:
            import gi
            gi.require_version("Gst", "1.0")
            from gi.repository import Gst, Gio, GLib  # noqa: F401
            Gst.init(None)
            if Gst.ElementFactory.find("pipewiresrc") is None:
                _deps = (False, f"PipeWire capture is missing ({install_hint('pipewire-gstreamer')})")
            elif Gst.ElementFactory.find("videoconvert") is None or Gst.ElementFactory.find("appsink") is None:
                _deps = (False, f"GStreamer plugins are missing ({install_hint('gstreamer1-plugins-base')})")
            else:
                _deps = (True, "")
        except (ImportError, ValueError) as exc:
            _deps = (False, f"GStreamer for Python is missing ({install_hint('python3-gobject')}): {exc}")
    return _deps


def available():
    return deps()[0]


class PortalError(RuntimeError):
    pass


class PipeWireCapture:
    def __init__(self):
        self._lock = threading.Lock()          # une seule négociation à la fois
        self._frame_lock = threading.Lock()
        self._sample = None
        self._frame_time = 0.0
        self._pipeline = None
        self._session = None
        self._bus = None
        self.error = None
        self.yuv_fallback = False

    # ------------------------------------------------------------ portail
    def _sender(self):
        return self._bus.get_unique_name()[1:].replace(".", "_")

    def _request(self, ctx, method, params, timeout, fd_list=False):
        """Appelle une méthode du portail et attend son signal Response."""
        from gi.repository import Gio, GLib
        token = "ruche" + secrets.token_hex(6)
        path = f"/org/freedesktop/portal/desktop/request/{self._sender()}/{token}"
        result = {}

        def on_response(_conn, _sender, _path, _iface, _signal, data):
            code, res = data.unpack()
            result["code"], result["res"] = code, res

        sid = self._bus.signal_subscribe(None, REQUEST, "Response", path, None,
                                         Gio.DBusSignalFlags.NONE, on_response)
        try:
            params = params(token)
            self._bus.call_sync(PORTAL, PORTAL_PATH, SCREENCAST, method, params, None,
                                Gio.DBusCallFlags.NONE, -1, None)
            deadline = time.monotonic() + timeout
            while "code" not in result:
                if time.monotonic() > deadline:
                    raise PortalError(f"no answer from the screen-sharing portal ({method})")
                if not ctx.iteration(False):
                    time.sleep(0.02)
        finally:
            self._bus.signal_unsubscribe(sid)
        if result["code"] == 1:
            raise PortalError("screen sharing was refused (click “Share” in the window that opens)")
        if result["code"] != 0:
            raise PortalError(f"screen-sharing portal error ({method}, code {result['code']})")
        return result["res"]

    def _prop(self, name):
        from gi.repository import Gio, GLib
        try:
            v = self._bus.call_sync(PORTAL, PORTAL_PATH, "org.freedesktop.DBus.Properties", "Get",
                                    GLib.Variant("(ss)", (SCREENCAST, name)), None,
                                    Gio.DBusCallFlags.NONE, 2000, None)
            return v.unpack()[0]
        except GLib.Error:
            return None

    def _open_stream(self, forget_token=False):
        from gi.repository import Gio, GLib
        self._bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        version = self._prop("version") or 1
        cursors = self._prop("AvailableCursorModes") or 0
        restore = None
        if forget_token:
            try:
                os.remove(_token_file())
            except OSError:
                pass
        elif version >= 4:
            try:
                with open(_token_file(), encoding="utf-8") as f:
                    restore = f.read().strip() or None
            except OSError:
                pass

        ctx = GLib.MainContext.new()
        ctx.push_thread_default()
        try:
            res = self._request(ctx, "CreateSession", lambda t: GLib.Variant("(a{sv})", ({
                "handle_token": GLib.Variant("s", t),
                "session_handle_token": GLib.Variant("s", "ruche" + secrets.token_hex(6)),
            },)), 30)
            session = res["session_handle"]
            self._session = session

            opts = {
                "handle_token": None,       # rempli plus bas
                "types": GLib.Variant("u", SOURCE_MONITOR),
                "multiple": GLib.Variant("b", False),
            }
            if cursors & CURSOR_HIDDEN:
                opts["cursor_mode"] = GLib.Variant("u", CURSOR_HIDDEN)
            if version >= 4:
                opts["persist_mode"] = GLib.Variant("u", PERSIST_UNTIL_REVOKED)
                if restore:
                    opts["restore_token"] = GLib.Variant("s", restore)

            def select(t):
                o = dict(opts)
                o["handle_token"] = GLib.Variant("s", t)
                return GLib.Variant("(oa{sv})", (session, o))
            self._request(ctx, "SelectSources", select, 30)

            # Start : c'est ici que KDE affiche la fenêtre « Partager l'écran »
            res = self._request(ctx, "Start", lambda t: GLib.Variant("(osa{sv})", (
                session, "", {"handle_token": GLib.Variant("s", t)})), 180)
            streams = res.get("streams") or []
            if not streams:
                raise PortalError("no screen was shared")
            node_id = streams[0][0]
            token = res.get("restore_token")
            if token:
                try:
                    os.makedirs(os.path.dirname(_token_file()), exist_ok=True)
                    with open(_token_file(), "w", encoding="utf-8") as f:
                        f.write(token)
                except OSError:
                    pass

            ret, fds = self._bus.call_with_unix_fd_list_sync(
                PORTAL, PORTAL_PATH, SCREENCAST, "OpenPipeWireRemote",
                GLib.Variant("(oa{sv})", (session, {})), GLib.VariantType("(h)"),
                Gio.DBusCallFlags.NONE, -1, None, None)
            fd = fds.get(ret.unpack()[0])
        finally:
            ctx.pop_thread_default()
        return fd, node_id

    def _close_session(self):
        if self._session and self._bus:
            from gi.repository import Gio
            try:
                self._bus.call_sync(PORTAL, self._session, "org.freedesktop.portal.Session", "Close",
                                    None, None, Gio.DBusCallFlags.NONE, 2000, None)
            except Exception:  # noqa: BLE001
                pass
        self._session = None

    # ------------------------------------------------------------ GStreamer
    def _start_pipeline(self, fd, node_id, strict=True):
        from gi.repository import Gst
        pipe = Gst.Pipeline.new("ruche-capture")
        src = Gst.ElementFactory.make("pipewiresrc", "src")
        if fd is not None:                     # flux du portail ; sinon PipeWire par défaut
            src.set_property("fd", fd)
        src.set_property("path", str(node_id))
        src.set_property("always-copy", True)
        src.set_property("do-timestamp", True)
        # formats RVB uniquement : un format vidéo compressé (NV12/YUV) fausse les couleurs
        # que la détection compare (ruche, sac, journal des quêtes)
        raw = Gst.ElementFactory.make("capsfilter", "raw")
        raw.set_property("caps", Gst.Caps.from_string(
            "video/x-raw,format={BGRx,BGRA,RGBx,RGBA,xRGB,ARGB,xBGR,ABGR,RGB,BGR}" if strict
            else "video/x-raw"))
        conv = Gst.ElementFactory.make("videoconvert", "conv")
        caps = Gst.ElementFactory.make("capsfilter", "caps")
        caps.set_property("caps", Gst.Caps.from_string("video/x-raw,format=BGRx"))
        sink = Gst.ElementFactory.make("appsink", "sink")
        for k, v in (("emit-signals", True), ("max-buffers", 1), ("drop", True), ("sync", False)):
            sink.set_property(k, v)
        for el in (src, raw, conv, caps, sink):
            pipe.add(el)
        src.link(raw)
        raw.link(conv)
        conv.link(caps)
        caps.link(sink)

        def on_sample(s):
            sample = s.emit("pull-sample")
            if sample is not None:
                with self._frame_lock:
                    self._sample = sample
                    self._frame_time = time.monotonic()
            return Gst.FlowReturn.OK
        sink.connect("new-sample", on_sample)
        if pipe.set_state(Gst.State.PLAYING) == Gst.StateChangeReturn.FAILURE:
            raise PortalError("could not start the PipeWire stream")
        self._pipeline = pipe

    def _pipeline_error(self):
        if self._pipeline is None:
            return "not started"
        from gi.repository import Gst
        bus = self._pipeline.get_bus()
        msg = bus.pop_filtered(Gst.MessageType.ERROR | Gst.MessageType.EOS)
        if msg is None:
            return None
        if msg.type == Gst.MessageType.EOS:
            return "screen sharing was stopped"
        err, _dbg = msg.parse_error()
        return f"PipeWire stream error: {err.message}"

    def stop(self):
        with self._lock:
            self._stop_locked()

    def _stop_locked(self):
        if self._pipeline is not None:
            from gi.repository import Gst
            self._pipeline.set_state(Gst.State.NULL)
            self._pipeline = None
        self._close_session()
        with self._frame_lock:
            self._sample = None

    def ensure_started(self, forget_token=False):
        """Démarre le partage (fenêtre KDE la première fois). Lève RuntimeError en cas d'échec."""
        ok, why = deps()
        if not ok:
            raise RuntimeError(why)
        with self._lock:
            if forget_token:
                self._stop_locked()
            elif self._pipeline is not None:
                err = self._pipeline_error()
                if err is None:
                    return
                self.error = err
                self._stop_locked()
            fd, node = self._open_stream(forget_token)
            self._start_pipeline(fd, node, strict=True)
            if self._wait_sample(5) is None:
                err = self._pipeline_error()
                # la source n'a pas d'image RVB (ex. NV12 seulement) : on accepte tout format
                self._stop_locked()
                fd, node = self._open_stream(False)
                self._start_pipeline(fd, node, strict=False)
                self.yuv_fallback = True
                self.error = f"lossless format unavailable ({err}); colors may be slightly off"
        if self._wait_sample(5) is None:
            raise RuntimeError("screen sharing started but no image was received")

    def _wait_sample(self, timeout):
        deadline = time.monotonic() + timeout
        while True:
            with self._frame_lock:
                if self._sample is not None:
                    return self._sample
            if time.monotonic() > deadline:
                return None
            time.sleep(0.03)

    def grab(self):
        """Dernière image du flux (PIL RGB)."""
        self.ensure_started()
        sample = self._wait_sample(5)
        if sample is None:
            raise RuntimeError("no image from screen sharing yet")
        from gi.repository import Gst
        st = sample.get_caps().get_structure(0)
        w, h = st.get_value("width"), st.get_value("height")
        buf = sample.get_buffer()
        ok, info = buf.map(Gst.MapFlags.READ)
        if not ok:
            raise RuntimeError("could not read the screen-sharing image")
        try:
            data = bytes(info.data)
        finally:
            buf.unmap(info)
        stride = len(data) // h
        return Image.frombuffer("RGB", (w, h), data, "raw", "BGRX", stride, 1).copy()


_capture = None
_capture_lock = threading.Lock()


def shutdown():
    """Arrête le partage d'écran (fermeture de l'application)."""
    if _capture is not None:
        _capture.stop()


def capture():
    """Instance partagée : un seul partage d'écran pour toute l'application."""
    global _capture
    with _capture_lock:
        if _capture is None:
            _capture = PipeWireCapture()
        return _capture
