#!/usr/bin/env python3
"""Envoie un message à tous les utilisateurs de Natrux.

Le message est ajouté à notices.json (à la racine du projet). Après un `git push`, chaque Natrux
ouvert le voit dans les 5 minutes (ou à son prochain lancement) : une fenêtre + une ligne dans
le journal. Chaque message n'est montré qu'une fois.

    python3 tools/notify.py "Titre" "Le message"            message normal
    python3 tools/notify.py "Titre" "Le message" --warning  message important (fenêtre d'alerte)
    python3 tools/notify.py "Titre" "Le message" --days 3   ne plus le montrer après 3 jours
    python3 tools/notify.py --list                          voir les messages
    python3 tools/notify.py --remove <id>                   retirer un message

Puis :  git add notices.json && git commit -m "Message" && git push
"""
import argparse
import datetime
import json
import os

PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "notices.json")


def load():
    try:
        with open(PATH, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {"notices": []}


def save(data):
    with open(PATH, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
        fh.write("\n")


def main():
    ap = argparse.ArgumentParser(description="Message pour tous les utilisateurs de Natrux.")
    ap.add_argument("title", nargs="?")
    ap.add_argument("message", nargs="?")
    ap.add_argument("--warning", action="store_true", help="message important")
    ap.add_argument("--days", type=int, help="ne plus le montrer après ce nombre de jours")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--remove")
    a = ap.parse_args()
    data = load()
    if a.list:
        for n in data["notices"]:
            print(f"{n['id']}  [{n.get('level', 'info')}]  {n['title']} — {n['message']}"
                  + (f"  (until {n['until']})" if n.get("until") else ""))
        if not data["notices"]:
            print("No message.")
        return
    if a.remove:
        before = len(data["notices"])
        data["notices"] = [n for n in data["notices"] if n["id"] != a.remove]
        save(data)
        print("Removed." if len(data["notices"]) < before else "No message with this id.")
        return
    if not a.title or not a.message:
        ap.error('give a title and a message: tools/notify.py "Title" "Message"')
    now = datetime.datetime.now()
    nid, k, ids = now.strftime("%Y%m%d-%H%M%S"), 1, {x["id"] for x in data["notices"]}
    while nid in ids:                                   # deux messages dans la même seconde
        k += 1
        nid = now.strftime("%Y%m%d-%H%M%S") + f"-{k}"
    n = {"id": nid, "title": a.title, "message": a.message,
         "level": "warning" if a.warning else "info"}
    if a.days:
        n["until"] = (now.date() + datetime.timedelta(days=a.days)).isoformat()
    data["notices"].append(n)
    save(data)
    print(f"Added message {n['id']}. Now send it:")
    print('  git add notices.json && git commit -m "Message for Natrux users" && git push')


if __name__ == "__main__":
    main()
