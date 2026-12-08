// Natrux — récupère les images du jeu utilisées par l'appli, dans un .zip.
// 1. Ouvre https://www.roblox.com (connecté), F12 → Console, colle ce fichier, Entrée.
// 2. Décompresse « natrux-game-pictures.zip » dans le dossier assets/ de Natrux, puis relance Natrux.
// Les images restent sur ton PC : elles ne sont jamais publiées sur GitHub.

(async () => {
  const ITEMS = [
    [3751022507, "Bamboo"],
    [3751023154, "Blue Flower"],
    [3751023295, "Cactus"],
    [3751023400, "Clover"],
    [3751023560, "Coconut"],
    [3751023703, "Dandelion"],
    [3751023843, "Mushroom"],
    [3751023951, "Pepper"],
    [3751024066, "Pineapple"],
    [3751024183, "Pine Tree"],
    [3751024316, "Pumpkin"],
    [3751024507, "Rose"],
    [3751024636, "Spider"],
    [3751024763, "Strawberry"],
    [3751024882, "Stump"],
    [3751025004, "Sunflower"],
    [15617806300, "Mountain Top"],
    [1472108394, "Honey Dispenser"],
    [2028574370, "Treat Dispenser"],
    [2028453814, "Blueberry Dispenser"],
    [1952740636, "Strawberry Dispenser"],
    [3012679528, "Coconut Dispenser"],
    [2504973496, "Glue Dispenser"],
    [1471854120, "Royal Jelly Dispenser"],
    [2060626836, "Ant Pass"],
    [17047440814, "Robo Pass"],
    [1442863427, "Blue Field Booster"],
    [1442859169, "Red Field Booster"],
    [3877732891, "Mountain Top Booster"],
    [15460476476, "Stump Snail"],
    [4866023963, "Mondo Chick"],
    [15460484122, "Polar Bear"],
    [4520882173, "Black Bear"],
    [1994552302, "Bucko Bee"],
    [1994584112, "Riley Bee"],
    [6077289006, "Honey Wreath"],
    [15618201939, "Stockings"],
    [6077173351, "Gingerbread House"],
    [6087907829, "Snow Machine"],
    [1838129181, "Gummy Beacon"],
    [15451172818, "page hive"],
    [2652424756, "page quests"],
    [3690982809, "page paths"],
    [1436824382, "bag"]
  ];
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  // ---------- petit créateur de .zip (sans compression : les PNG le sont déjà) ----------
  const CRC = new Uint32Array(256).map((_, n) => {
    let c = n;
    for (let k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1;
    return c >>> 0;
  });
  const crc32 = (buf) => {
    let c = 0xFFFFFFFF;
    for (let i = 0; i < buf.length; i++) c = CRC[(c ^ buf[i]) & 0xFF] ^ (c >>> 8);
    return (c ^ 0xFFFFFFFF) >>> 0;
  };
  function makeZip(files) {                      // files : [{ name, data: Uint8Array }]
    const enc = new TextEncoder();
    const parts = [], central = [];
    let offset = 0;
    for (const f of files) {
      const name = enc.encode(f.name), crc = crc32(f.data), size = f.data.length;
      const head = new DataView(new ArrayBuffer(30));
      head.setUint32(0, 0x04034b50, true); head.setUint16(4, 20, true); head.setUint16(6, 0x0800, true);
      head.setUint16(8, 0, true); head.setUint32(14, crc, true); head.setUint32(18, size, true);
      head.setUint32(22, size, true); head.setUint16(26, name.length, true);
      parts.push(head, name, f.data);
      const cen = new DataView(new ArrayBuffer(46));
      cen.setUint32(0, 0x02014b50, true); cen.setUint16(4, 20, true); cen.setUint16(6, 20, true);
      cen.setUint16(8, 0x0800, true); cen.setUint32(16, crc, true); cen.setUint32(20, size, true);
      cen.setUint32(24, size, true); cen.setUint16(28, name.length, true); cen.setUint32(42, offset, true);
      central.push(cen, name);
      offset += 30 + name.length + size;
    }
    const cenSize = central.reduce((n, p) => n + p.byteLength, 0);
    const end = new DataView(new ArrayBuffer(22));
    end.setUint32(0, 0x06054b50, true); end.setUint16(8, files.length, true); end.setUint16(10, files.length, true);
    end.setUint32(12, cenSize, true); end.setUint32(16, offset, true);
    return new Blob([...parts, ...central, end], { type: "application/zip" });
  }


  const ids = ITEMS.map((x) => x[0]).join(",");
  const r = await fetch(`https://thumbnails.roblox.com/v1/assets?assetIds=${ids}&returnPolicy=PlaceHolder&size=420x420&format=Png&isCircular=false`, { credentials: "include" });
  if (!r.ok) { console.error("Roblox a refusé la demande (" + r.status + "). Réessaie dans une minute."); return; }
  const urls = new Map((await r.json()).data.filter((t) => t.imageUrl).map((t) => [t.targetId, t.imageUrl]));
  const files = [];
  for (const [id, name] of ITEMS) {
    const url = urls.get(id);
    if (!url) continue;
    try {
      const img = await fetch(url);
      files.push({ name: `${name.replace(/[\\/:*?"<>|]/g, "_")} [${id}].png`, data: new Uint8Array(await img.arrayBuffer()) });
    } catch (e) { console.warn("Pas pu récupérer", name); }
    await sleep(200);
  }
  const a = document.createElement("a");
  a.href = URL.createObjectURL(makeZip(files));
  a.download = "natrux-game-pictures.zip";
  document.body.appendChild(a); a.click();
  console.log(`Fini : ${files.length} images sur ${ITEMS.length} dans natrux-game-pictures.zip`);
})();
