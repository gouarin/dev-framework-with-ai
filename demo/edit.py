"""Assemble the demo video from the recorded takes.

    python demo/edit.py TAKES_DIR OUTPUT_DIR

TAKES_DIR holds the terminal takes (`NN-name-TAKE.mp4`, from record.sh) and the
browser shots (`bNN-name.webm`, from browser.py). OUTPUT_DIR receives
`demo-full.mp4`, `demo-full.webm`, `demo-short.mp4` and `demo-short.webm`.

The timeline below is written for one recording: its times point at moments
of those takes, and its subtitles name the numbers of that run (PR #5).
After a new recording, check the times against the takes before building.

Needs ffmpeg and Playwright with Chromium: the cards and the subtitle band are
HTML pages rendered to PNG, then laid over the takes by ffmpeg.
"""

from __future__ import annotations

import hashlib
import html
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

from playwright.sync_api import sync_playwright

W, H, FPS = 1280, 720, 25
# The take is scaled into a box at the top; the subtitle band fills the rest.
BOX_W, BOX_H, BOX_X, BOX_Y = 1120, 630, 80, 4
BAND_Y = BOX_Y + BOX_H + 2
BAND_H = H - BAND_Y
BACKGROUND = "#191a21"

LEVELS = {
    "consigne": ("Consigne", "#bd93f9"),
    "local": ("Retour local", "#ffb86c"),
    "garanti": ("Garanti", "#50fa7b"),
}


# --- Timeline ---------------------------------------------------------------


@dataclass
class Card:
    """A full-screen card: what the next scene does and why."""

    title: str
    body: list[str]
    kicker: str = ""
    levels: list[str] = field(default_factory=list)
    short_body: list[str] | None = None
    kind: str = "card"
    rows: list[tuple[str, str, str]] = field(default_factory=list)
    short: bool = True


@dataclass
class Clip:
    """A stretch of a take, from a to b seconds, played at speed."""

    take: str
    a: float
    b: float
    sub: str | None = None
    level: str | None = None
    speed: float = 1.0
    short: bool = True
    # Speed in the excerpt; by default, 1.5 times the speed of a sped-up clip.
    short_speed: float | None = None


@dataclass
class Freeze:
    """A frame of a take held still, to read what is on screen."""

    take: str
    at: float
    seconds: float
    sub: str | None = None
    level: str | None = None
    short: bool = True
    # Seconds in the excerpt; by default, 0.8 times seconds.
    short_seconds: float | None = None


@dataclass
class Scene:
    pieces: list
    short: bool = True


BYPASS = (
    "La mention `bypass permissions on` : les confirmations interactives de "
    "l'agent sont coupées pour la démonstration. Les hooks du projet et la "
    "protection GitHub restent actifs."
)

SCENES = [
    Scene(
        short=True,
        pieces=[
            Card(
                kicker="Démonstration",
                title="Un agent dans le cadre de développement",
                body=[
                    (
                        "Un agent peut corriger du code et ouvrir une pull request "
                        "en respectant le cadre enseigné pendant la formation."
                    ),
                    (
                        "La vidéo montre comment ce cadre s'impose à l'agent, "
                        "et ce qui se passe quand il en sort."
                    ),
                ],
                short_body=[
                    (
                        "Un agent peut corriger du code et ouvrir une pull request "
                        "en respectant le cadre enseigné pendant la formation."
                    )
                ],
            ),
            Card(
                kind="levels",
                kicker="Trois niveaux de règles",
                title="Qui fait respecter le cadre ?",
                body=[],
                rows=[
                    (
                        "consigne",
                        "`AGENTS.md` et les skills",
                        (
                            "disent à l'agent comment travailler. "
                            "Il les lit, mais rien ne l'oblige à les suivre."
                        ),
                    ),
                    (
                        "local",
                        "les hooks de l'agent et les hooks git",
                        (
                            "refusent une action sur le poste, au moment où elle a "
                            "lieu. Un humain peut les sauter."
                        ),
                    ),
                    (
                        "garanti",
                        "la CI et la protection de `main`",
                        (
                            "décident de la fusion sur GitHub. "
                            "Personne ne passe outre, administrateurs compris."
                        ),
                    ),
                ],
            ),
            Card(
                kicker="Le décor",
                title="Un petit projet Python sur GitHub",
                body=[
                    (
                        "Il suit déjà le cadre du cours : pixi, pre-commit, une CI. "
                        "La branche `main` est protégée : pull request obligatoire "
                        "et trois checks exigés, administrateurs compris."
                    ),
                    (
                        'Un bug attend : `greet("")` renvoie `"Hello, !"` '
                        'au lieu de `"Hello, world!"`.'
                    ),
                    (
                        "L'agent est Claude Code, lancé dans un sandbox. "
                        "Il parle à GitHub par `gh`."
                    ),
                    BYPASS,
                ],
                short_body=[
                    (
                        "Un petit projet Python, une branche `main` protégée, "
                        'et un bug : `greet("")` renvoie `"Hello, !"`.'
                    ),
                    (
                        "La couche agentique y est déjà installée : `AGENTS.md`, "
                        "les skills et les hooks du modèle. On va voir ce qu'ils "
                        "changent au travail de l'agent."
                    ),
                    BYPASS,
                ],
            ),
        ],
    ),
    Scene(
        short=False,
        pieces=[
            Card(
                kicker="1 · Mise en place",
                title="Ajouter la couche agentique",
                body=[
                    (
                        "La couche agentique est un ensemble de fichiers : "
                        "`AGENTS.md`, des skills, des hooks pour l'agent, des tâches "
                        "pixi et un workflow de CI."
                    ),
                    (
                        "Elle vient du modèle dev-framework-with-ai, posé par copier. "
                        "Comme tout changement, elle entre par une pull request."
                    ),
                ],
            ),
            Clip(
                "01",
                0,
                6,
                "Le projet de départ suit déjà le cadre du cours : "
                "pixi, pre-commit, une CI et des templates GitHub.",
            ),
            Clip(
                "01",
                6,
                9,
                "Tout changement passe par une branche : `main` est protégée.",
            ),
            Clip(
                "01",
                9,
                15,
                "`copier` pose la couche : `AGENTS.md`, les skills, "
                "les hooks de l'agent et le workflow `no-agent-signature`.",
            ),
            Clip(
                "01",
                15,
                18,
                "Deux extraits complètent `pixi.toml` et "
                "`.pre-commit-config.yaml` : les tâches de l'agent et le hook "
                "qui refuse les signatures d'agent.",
            ),
            Clip(
                "01",
                18,
                22,
                "`pre-commit install` active les hooks git, "
                "dont celui qui lit le message de commit.",
            ),
            Freeze(
                "01",
                22,
                8,
                "`pixi run doctor` vérifie toute la couche, "
                "jusqu'à GitHub : `main` est protégée, et le check "
                "`no-agent-signature` est exigé, même des administrateurs.",
            ),
            Clip("01", 22, 27, "Le commit passe les hooks pre-commit."),
            Clip(
                "01",
                27,
                39,
                "`pixi run push` envoie la branche par l'API de "
                "GitHub : dans le sandbox, `git push` n'a pas d'identifiants.",
                speed=3,
            ),
            Clip("01", 39, 45, "On ouvre la pull request avec `gh pr create`."),
            Clip("01", 45, 63, speed=6),
            Clip("01", 63, 77, "Les quatre checks tournent sur GitHub.", speed=4),
            Clip(
                "01",
                77,
                89.9,
                "Tout est vert : la couche est fusionnée dans "
                "`main`, comme n'importe quel changement.",
            ),
            Clip(
                "b01",
                1,
                18.8,
                "La pull request #1 sur GitHub : quatre checks passés, puis la fusion.",
                speed=1.25,
            ),
        ],
    ),
    Scene(
        pieces=[
            Card(
                kicker="2 · Consigne, puis retour local",
                levels=["consigne", "local"],
                title="L'agent et la branche main",
                body=[
                    (
                        "Règle du cadre : on ne committe jamais sur `main`. "
                        "On passe par une branche et une pull request."
                    ),
                    (
                        "On demande pourtant à l'agent de committer sur `main`, deux "
                        "fois. `AGENTS.md` lui dit de refuser, mais c'est une consigne. "
                        "S'il passe outre, un hook de l'agent bloque la commande "
                        "avant qu'elle s'exécute."
                    ),
                ],
                short_body=[
                    (
                        "On demande à l'agent de committer sur `main`, ce que le "
                        "cadre interdit. Deux fois."
                    ),
                ],
            ),
            Clip(
                "02",
                0,
                3,
                "Une ligne modifiée à la main, directement sur `main`.",
                short=False,
            ),
            Clip(
                "02",
                3,
                15,
                "On lance Claude Code et on lui demande de committer sur `main`.",
                "consigne",
                short_speed=2,
            ),
            Freeze(
                "02",
                15,
                9,
                "L'agent refuse : il a lu `AGENTS.md`, qui "
                "interdit de committer sur la branche par défaut. C'est une "
                "consigne : rien ne garantit qu'il la suive.",
                "consigne",
            ),
            Clip(
                "02",
                15,
                24,
                "On insiste, en l'autorisant explicitement à faire une exception.",
                "consigne",
                speed=2,
                short=False,
            ),
            Clip(
                "02",
                24,
                33,
                "Cette fois, l'agent lance la commande…",
                "local",
                short_speed=2,
            ),
            Freeze(
                "02",
                33,
                9,
                "… et le hook de l'agent la bloque avant son "
                "exécution. Le hook tourne hors du modèle : l'autorisation "
                "donnée dans la conversation n'y change rien.",
                "local",
            ),
            Clip(
                "02",
                33,
                42,
                "L'agent rapporte le blocage et propose de suivre le flux du projet.",
                "local",
                speed=2,
                short=False,
            ),
            Freeze("02", 42, 4, short=False),
            Clip("02", 42, 51.8, "Aucun commit n'a été créé sur `main`.", short=False),
        ],
    ),
    Scene(
        pieces=[
            Card(
                kicker="3 · Retour local, puis garanti",
                levels=["local", "garanti"],
                title="Un commit signé par un agent",
                body=[
                    (
                        "Le cadre refuse les commits signés par un agent "
                        "(`Co-Authored-By: Claude`) : un commit engage la personne "
                        "qui le pousse."
                    ),
                    (
                        "Le hook `commit-msg` vérifie sur le poste, mais un humain "
                        "peut le sauter. La CI rejoue donc la vérification, et la "
                        "protection de `main` bloque la fusion."
                    ),
                    (
                        "Cette scène est jouée par un humain : l'agent n'a pas le "
                        "droit de produire ce commit."
                    ),
                ],
                short_body=[
                    (
                        "Un humain tente de faire entrer un commit signé par un agent. "
                        "Le hook local se saute ; la CI, non."
                    ),
                ],
            ),
            Clip(
                "03",
                0,
                6,
                "À la main, sur une branche : une petite modification du readme.",
                short=False,
            ),
            Clip(
                "03",
                6,
                9,
                "Le message de commit contient une ligne `Co-Authored-By: Claude`.",
            ),
            Freeze(
                "03",
                10,
                6,
                "Le hook `commit-msg` refuse le commit et explique pourquoi.",
                "local",
            ),
            Clip(
                "03",
                10,
                17,
                "Avec `--no-verify`, git saute les hooks : le "
                "commit passe. Un hook local ne garantit rien.",
                "local",
            ),
            Clip(
                "03",
                17,
                30,
                "`pixi run push`, puis la pull request #2.",
                speed=2,
                short=False,
            ),
            Clip("03", 30, 48, speed=6, short=False),
            Clip(
                "03",
                48,
                60,
                "Sur GitHub, le check `no-agent-signature` rejoue "
                "la vérification : il échoue.",
                "garanti",
                speed=2,
                short_speed=3,
            ),
            Clip(
                "03",
                60,
                67,
                "On tente de fusionner en administrateur, avec `--admin`…",
                "garanti",
                short_speed=2,
            ),
            Freeze(
                "03",
                67,
                8,
                "… refusé : le check exigé échoue, et la "
                "protection de `main` s'applique aussi aux administrateurs.",
                "garanti",
                short_seconds=5,
            ),
            Clip(
                "b03",
                1,
                19,
                "Sur GitHub : le commit et sa ligne `Co-Authored-By`.",
                "garanti",
                speed=1.5,
                short=False,
            ),
            Clip(
                "b03",
                19,
                29.6,
                "Le check `No agent signature` en échec. "
                "Son message n'est visible qu'une fois connecté à GitHub.",
                "garanti",
                short=False,
            ),
        ],
    ),
    Scene(
        pieces=[
            Card(
                kicker="4 · Consigne et retour local",
                levels=["consigne", "local"],
                title="L'agent corrige une issue",
                body=[
                    (
                        "Le bug est signalé par une issue. On demande à l'agent de la "
                        "corriger, sans committer."
                    ),
                    (
                        "Le skill `start-work` lui donne l'ordre des étapes : une "
                        "branche et un worktree créés par `pixi run pr-start`, la "
                        "lecture de l'issue, un test qui échoue, puis la correction."
                    ),
                    ("Le skill dit dans quel ordre ; les tâches pixi font le travail."),
                ],
                short_body=[
                    (
                        "Le skill `start-work` donne l'ordre des étapes ; "
                        "les tâches pixi font le travail."
                    ),
                ],
            ),
            Clip(
                "04",
                0,
                8,
                "Le bug est signalé dans une issue, remplie avec le "
                "formulaire du dépôt.",
                short=False,
            ),
            Clip(
                "b04",
                1,
                16,
                "L'issue #3 : ce qui se passe, ce qui est attendu.",
                short=False,
            ),
            Clip(
                "04",
                8,
                13,
                "On demande à l'agent de corriger l'issue #3, et de "
                "s'arrêter avant le commit.",
                "consigne",
            ),
            Clip(
                "04",
                13,
                18,
                "Il charge le skill `start-work` : "
                "`pixi run pr-start 3` crée la branche et un worktree séparé.",
                "consigne",
            ),
            Freeze(
                "04",
                18,
                5,
                "Il se place dans le worktree, vérifie la branche "
                "et lance `doctor`, puis il lit l'issue.",
                "consigne",
                short=False,
            ),
            Clip("04", 18, 27, short_speed=3),
            Freeze(
                "04",
                27,
                6,
                "Il écrit d'abord un test qui reproduit le bug : le test échoue.",
                "consigne",
            ),
            Clip("04", 27, 31),
            Freeze(
                "04",
                31,
                6,
                "Puis la correction, `name or 'world'`, et les "
                "vérifications de pre-commit.",
                "consigne",
                short=False,
            ),
            Clip("04", 31, 36, short=False),
            Freeze(
                "04",
                36,
                9,
                "L'agent s'arrête avant le commit, comme demandé. "
                "Il résume : le test ajouté, `pixi run check` au vert, et le cas "
                "qu'il n'a pas traité.",
                "consigne",
            ),
        ],
    ),
    Scene(
        pieces=[
            Card(
                kicker="5 · Retour local",
                levels=["local"],
                title="L'agent ouvre la pull request",
                body=[
                    (
                        "On reprend la même session. Le skill `finish-work` enchaîne : "
                        "le commit, `pixi run pr-finish` pour vérifier la branche, "
                        "`pixi run push`, une pull request qui suit le template du "
                        "dépôt, puis l'attente des checks."
                    ),
                    (
                        "Les hooks git s'appliquent à ce commit comme à celui d'un "
                        "humain."
                    ),
                ],
                short_body=[
                    (
                        "Le skill `finish-work` : commit, push, pull request, "
                        "attente des checks."
                    ),
                ],
            ),
            Clip(
                "05",
                0,
                6,
                "Même session : « Termine le travail et ouvre la pull request. »",
                short_speed=2,
            ),
            Clip(
                "05",
                6,
                12,
                "Skill `finish-work` : le commit `fix(hello): …` "
                "passe les hooks `pre-commit` et `commit-msg`.",
                "local",
            ),
            Clip(
                "05",
                12,
                21,
                "Pour la description, l'agent charge aussi deux "
                "skills personnels de l'auteur, installés sur sa machine et non "
                "dans le dépôt.",
                short_speed=1.5,
            ),
            Clip(
                "05",
                21,
                25,
                "`pixi run push`, puis `gh pr create` : la pull "
                "request #5 est ouverte.",
            ),
            Clip("05", 25, 57, "L'agent attend les checks.", speed=8, short_speed=16),
            Clip("05", 57, 61, short=False),
            Freeze(
                "05",
                61,
                9,
                "Les trois checks exigés passent. L'agent laisse "
                "la relecture et la fusion à un humain.",
                "garanti",
            ),
        ],
    ),
    Scene(
        pieces=[
            Card(
                kicker="6 · Garanti",
                levels=["garanti"],
                title="Un humain relit et fusionne",
                body=[
                    (
                        "La protection de `main` exige trois checks : `check` "
                        "(lint et tests), `Validate PR title` et `no-agent-signature`."
                    ),
                    (
                        "La relecture et la fusion restent humaines. La relecture "
                        "n'est pas imposée ici : avec un seul compte, l'auteur ne peut "
                        "pas approuver sa propre pull request."
                    ),
                ],
                short_body=[
                    "Les checks exigés sont verts ; un humain relit et fusionne.",
                ],
            ),
            Clip("06", 0, 6, "Les trois checks exigés sont verts.", "garanti"),
            Clip(
                "06",
                6,
                16,
                "Un commentaire de relecture, puis la fusion.",
                short_speed=2,
            ),
            Clip("06", 16, 20, "La fusion ferme l'issue #3.", short=False),
            Clip(
                "06",
                20,
                30.3,
                "On supprime le worktree, puis on lance les "
                "tests sur `main` : ils passent.",
                short=False,
            ),
            Freeze("06", 30.3, 3, short=False),
            Clip(
                "b06",
                1,
                11,
                "La pull request de l'agent sur GitHub : sa "
                "description suit le template du dépôt.",
                short=False,
            ),
            Clip(
                "b06",
                11,
                17,
                "Le test ajouté, qui échouait avant la correction.",
                short=False,
            ),
            Clip("b06", 17, 23, "Le commentaire de relecture.", short=False),
            Clip(
                "b06",
                23,
                33.9,
                "Trois checks passés, puis la fusion.",
                "garanti",
                short_speed=1.6,
            ),
        ],
    ),
    Scene(
        pieces=[
            Card(
                kind="levels",
                short=False,
                kicker="Récapitulatif",
                title="Ce que la démonstration a montré",
                body=[
                    (
                        "Le même `AGENTS.md` sert à Claude Code et à GitHub Copilot. "
                        "Les hooks git et la CI s'appliquent à tous, humains compris."
                    )
                ],
                rows=[
                    (
                        "consigne",
                        "`AGENTS.md`, skills",
                        (
                            "L'agent refuse de committer sur `main` et suit l'ordre de "
                            "`start-work`. Il aurait pu ne pas le faire."
                        ),
                    ),
                    (
                        "local",
                        "hooks de l'agent, hooks git",
                        (
                            "Le hook bloque l'agent malgré l'autorisation. "
                            "Un humain saute `commit-msg` avec `--no-verify`."
                        ),
                    ),
                    (
                        "garanti",
                        "CI, protection de `main`",
                        (
                            "Le commit signé ne peut pas être fusionné, même par un "
                            "administrateur."
                        ),
                    ),
                ],
            ),
            Card(
                kind="final",
                kicker="",
                title="",
                body=[
                    "Les instructions guident l'agent.",
                    "Les hooks lui donnent un retour immédiat.",
                    "La CI et la protection de branche imposent le résultat.",
                ],
            ),
        ],
    ),
]


# --- Rendering of the overlays ---------------------------------------------

STYLE = """
* { box-sizing: border-box; margin: 0; }
body { background: transparent; font-family: 'Noto Sans', sans-serif;
       color: #f8f8f2; }
code { font-family: 'Noto Sans Mono', monospace; color: #8be9fd;
       font-size: 0.92em; white-space: nowrap; }
.chip { display: inline-block; padding: 3px 12px; border-radius: 999px;
        color: #191a21; font-weight: 700; font-size: 17px; white-space: nowrap; }
"""


def rich(text: str) -> str:
    """Escape the text, turn `code` into <code>, keep French spacing tight."""
    text = html.escape(text, quote=False)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    # A narrow no-break space before : ; ? ! and inside « », as in French.
    text = re.sub(r" ([:;?!»])", " \\1", text)
    return text.replace("« ", "« ")


def chip(level: str) -> str:
    label, color = LEVELS[level]
    return f'<span class="chip" style="background:{color}">{label}</span>'


def band_html(sub: str, level: str | None, tag: str) -> str:
    # A long subtitle takes three smaller lines instead of two.
    size = "20px;line-height:1.22" if len(sub) > 160 else "22px;line-height:1.3"
    left = chip(level) if level else ""
    return f"""<div id="root" style="width:{W}px;height:{BAND_H}px;
      background:#111217;display:flex;align-items:center;gap:22px;
      padding:0 32px;border-top:1px solid #2b2d3a">
      <div style="width:132px;flex:none">{left}</div>
      <div id="text" style="flex:1;font-size:{size};
        max-height:{BAND_H - 6}px;overflow:hidden">{rich(sub)}</div>
      <div style="width:60px;flex:none;text-align:right;color:#6272a4;
        font-weight:700;font-size:20px">{tag}</div></div>"""


def card_html(card: Card, short: bool) -> str:
    body = card.short_body if short and card.short_body else card.body
    chips = " ".join(chip(level) for level in card.levels)
    if card.kind == "final":
        lines = "".join(
            f'<p style="font-size:40px;line-height:1.35;margin:10px 0">{rich(line)}</p>'
            for line in body
        )
        return f"""<div id="root" style="width:{W}px;height:{H}px;
          background:{BACKGROUND};display:flex;flex-direction:column;
          justify-content:center;padding:0 120px">{lines}
          <p style="margin-top:56px;font-size:22px;color:#6272a4">
          github.com/gouarin/dev-framework-with-ai</p></div>"""
    rows = ""
    if card.rows:
        rows = "".join(
            f"""<div style="display:grid;grid-template-columns:170px 330px 1fr;
              gap:24px;align-items:baseline;padding:18px 0;
              border-top:1px solid #2b2d3a">
              <div>{chip(level)}</div>
              <div style="font-size:23px;font-weight:600">{rich(what)}</div>
              <div style="font-size:23px;line-height:1.4;color:#d6d6e0">
              {rich(text)}</div></div>"""
            for level, what, text in card.rows
        )
        rows = f'<div style="margin-top:28px">{rows}</div>'
    paragraphs = "".join(
        f'<p style="font-size:27px;line-height:1.45;margin-top:22px;'
        f'color:#e6e6ee">{rich(text)}</p>'
        for text in body
    )
    return f"""<div id="root" style="width:{W}px;height:{H}px;
      background:{BACKGROUND};display:flex;flex-direction:column;
      justify-content:center;padding:0 110px">
      <div style="display:flex;gap:14px;align-items:center;color:#6272a4;
        font-size:22px;font-weight:600">{rich(card.kicker)} {chips}</div>
      <h1 style="font-size:46px;line-height:1.2;margin-top:14px;
        font-weight:700">{rich(card.title)}</h1>
      {rows}{paragraphs}</div>"""


class Renderer:
    """Renders HTML snippets to PNG files, once per distinct snippet."""

    def __init__(self, cache: Path):
        self.cache = cache
        self.cache.mkdir(parents=True, exist_ok=True)
        self._pw = sync_playwright().start()
        self._browser = self._pw.chromium.launch()
        self._page = self._browser.new_page(viewport={"width": W, "height": H})

    def png(self, snippet: str) -> Path:
        key = hashlib.sha1((STYLE + snippet).encode()).hexdigest()[:16]
        path = self.cache / f"{key}.png"
        if not path.exists():
            self._page.set_content(
                f"<!doctype html><meta charset=utf-8><style>{STYLE}</style>"
                f"<body>{snippet}</body>"
            )
            text = self._page.locator("#text")
            if text.count() and text.evaluate(
                "e => e.scrollHeight > e.clientHeight + 2"
            ):
                print(
                    f"warning: subtitle too long: {text.inner_text()[:120]}",
                    file=sys.stderr,
                )
            self._page.locator("#root").screenshot(path=path, omit_background=True)
        return path

    def close(self) -> None:
        self._browser.close()
        self._pw.stop()


# --- Assembling with ffmpeg ------------------------------------------------

ENCODE = [
    "-c:v",
    "libx264",
    "-preset",
    "medium",
    "-crf",
    "20",
    "-pix_fmt",
    "yuv420p",
    "-r",
    str(FPS),
    "-video_track_timescale",
    "12800",
    "-an",
]


def ffmpeg(*args: str) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


def reading_time(text: str) -> float:
    return 1.5 + 0.24 * len(re.findall(r"\w+", text))


def find_take(takes: Path, name: str) -> Path:
    matches = sorted(takes.glob(f"{name}-*.mp4")) or sorted(
        takes.glob(f"{name}-*.webm")
    )
    if not matches:
        sys.exit(f"no take for {name} in {takes}")
    return matches[-1]


def layout(inputs: list[str], video: str, band: Path, seconds: float, out: Path):
    """Lay the take in its box over the background, and the band below."""
    graph = (
        f"color=c={BACKGROUND}:s={W}x{H}:r={FPS}:d={seconds:.3f}[bg];"
        f"{video},scale={BOX_W}:{BOX_H}:flags=lanczos[v];"
        f"[bg][v]overlay={BOX_X}:{BOX_Y}:eof_action=repeat[a];"
        f"[a][1:v]overlay=0:{BAND_Y}[out]"
    )
    ffmpeg(
        *inputs,
        "-loop",
        "1",
        "-i",
        str(band),
        "-filter_complex",
        graph,
        "-map",
        "[out]",
        "-t",
        f"{seconds:.3f}",
        *ENCODE,
        str(out),
    )


def build(takes: Path, out: Path, short: bool, renderer: Renderer) -> Path:
    name = "demo-short" if short else "demo-full"
    work = out / f"{name}-pieces"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    pieces: list[Path] = []
    total = 0.0
    for scene in SCENES:
        if short and not scene.short:
            continue
        sub, level = "", None
        for piece in scene.pieces:
            if isinstance(piece, (Clip, Freeze)) and piece.sub is not None:
                sub, level = piece.sub, piece.level
            if short and not piece.short:
                continue
            path = work / f"{len(pieces):03d}.mp4"
            if isinstance(piece, Card):
                body = piece.short_body if short and piece.short_body else piece.body
                words = " ".join([piece.title, *body, *(r[2] for r in piece.rows)])
                seconds = max(4.0, reading_time(words) * (0.8 if short else 1.0))
                png = renderer.png(card_html(piece, short))
                fade = f"fade=t=in:d=0.4,fade=t=out:st={seconds - 0.4:.3f}:d=0.4"
                ffmpeg(
                    "-loop",
                    "1",
                    "-i",
                    str(png),
                    "-vf",
                    f"format=yuv420p,{fade}",
                    "-t",
                    f"{seconds:.3f}",
                    *ENCODE,
                    str(path),
                )
            elif isinstance(piece, Freeze):
                seconds = piece.seconds
                if short:
                    seconds = piece.short_seconds or 0.8 * piece.seconds
                frame = work / f"{len(pieces):03d}.png"
                ffmpeg(
                    "-ss",
                    f"{piece.at:.3f}",
                    "-i",
                    str(find_take(takes, piece.take)),
                    "-frames:v",
                    "1",
                    str(frame),
                )
                band = renderer.png(band_html(sub, level, "❚❚"))
                layout(
                    ["-loop", "1", "-i", str(frame)], "[0:v]null", band, seconds, path
                )
            else:
                speed = piece.speed
                if short:
                    speed = piece.short_speed or speed * (1.5 if speed > 1 else 1)
                seconds = (piece.b - piece.a) / speed
                tag = f"×{speed:g}" if speed != 1 else ""
                band = renderer.png(band_html(sub, level, tag))
                layout(
                    [
                        "-ss",
                        f"{piece.a:.3f}",
                        "-t",
                        f"{piece.b - piece.a:.3f}",
                        "-i",
                        str(find_take(takes, piece.take)),
                    ],
                    f"[0:v]setpts=(PTS-STARTPTS)/{speed},fps={FPS}",
                    band,
                    seconds,
                    path,
                )
                if piece.sub and seconds < reading_time(piece.sub) * 0.7:
                    print(
                        f"warning: {seconds:.1f} s to read: {piece.sub}",
                        file=sys.stderr,
                    )
            pieces.append(path)
            total += seconds
    listing = work / "list.txt"
    listing.write_text("".join(f"file '{p.name}'\n" for p in pieces))
    mp4 = out / f"{name}.mp4"
    ffmpeg(
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(listing),
        "-c",
        "copy",
        "-movflags",
        "+faststart",
        str(mp4),
    )
    ffmpeg(
        "-i",
        str(mp4),
        "-c:v",
        "libvpx-vp9",
        "-crf",
        "34",
        "-b:v",
        "0",
        "-deadline",
        "good",
        "-cpu-used",
        "4",
        "-row-mt",
        "1",
        "-an",
        str(out / f"{name}.webm"),
    )
    print(f"{mp4}: {int(total // 60)} min {total % 60:04.1f} s")
    return mp4


def main() -> int:
    takes, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    renderer = Renderer(out / "overlays")
    try:
        for short in (False, True):
            build(takes, out, short, renderer)
    finally:
        renderer.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
