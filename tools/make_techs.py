"""Install 1936 technology grants from vanilla country histories."""
import argparse
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
import re
from textwrap import indent

from fix_vanilla_leftovers import cut, mask, parse
from kytai_irakut_data import KYT
import lore_data as L


GAME = Path("D:/SteamLibrary/steamapps/common/Hearts of Iron IV")
START = (1936, 1, 1)
BEGIN = "# KTITS_TECH_BEGIN (tools/make_techs.py, do not edit by hand)"
END = "# KTITS_TECH_END"
AIR_BLOCK = re.compile(r"(?m)^# BEGIN KTITS STARTING AIR\b[\s\S]*?^# END KTITS STARTING AIR\b")
MINIMUM = "set_technology = {\n\tinfantry_weapons = 1\n}"
TECH = re.compile(r"(\w+)\s*=\s*(0|1|yes|no)\b")
DATE = re.compile(r"\d+\.\d+\.\d+")
BRANCHES = {"if", "else_if", "else"}

# Keys here are lore IDs. The RandomParadox tags are resolved by country colour.
PROTOTYPES = {
    "CSL": None, "SVS": "SOV", "TMR": "GER", "BRT": "ENG", "SOY": "FRA",
    "BLK": "JAP", "IRK": "PAK", "IRR": "RAJ", "TRV": "INS", "CEY": "SRL",
    "MUS": "SIA", "MGN": "MON", "SVA": "SWE", "ZLD": "BEL", "ADL": "SWI",
    "FDP": "POL", "Z05": "SPR", "Z06": "SPR",
}


@dataclass
class Block:
    key: str
    start: int
    opening: int
    end: int
    children: list["Block"] = field(default_factory=list)


def blocks(text):
    root = Block("", 0, 0, len(text))
    stack = [root]
    for key, start, opening, end, _, depth in parse(text):
        stack = stack[:depth + 1]
        node = Block((key or "").lower(), start, opening, end)
        stack[-1].children.append(node)
        stack.append(node)
    return root.children


def date(key):
    return tuple(map(int, key.split("."))) if DATE.fullmatch(key) else None


def render(key, body):
    return f"{key} = {{\n{indent(body, chr(9))}\n}}"


def dlc_limit(text, node):
    src = text[node.start:node.end]
    keys = set(re.findall(r"(?i)\b([a-z_]+)\s*=", mask(src).lower()))
    if keys - {"limit", "has_dlc", "and", "or", "not", "nor"}:
        raise ValueError(f"Unexpected non-DLC technology condition: {src}")
    return src


def project_techs(text, node):
    """Project a vanilla history block onto technology grants and their DLC limits."""
    key = node.key
    stamp = date(key)
    if stamp and stamp > START:
        return ""
    if key == "set_technology":
        body = mask(text[node.opening + 1:node.end - 1])
        if TECH.sub("", body).strip():
            raise ValueError(f"Unsupported set_technology entries: {body}")
        return render(key, "\n".join(f"{tech} = {value}" for tech, value in TECH.findall(body))) if body.strip() else ""
    if key == "limit":
        return ""

    children = [(child, project_techs(text, child)) for child in node.children]
    if not any(projection for _, projection in children):
        return ""
    if key not in BRANCHES and not stamp:
        raise ValueError(f"Unexpected scope containing start technologies: {key}")
    body = []
    for index, (child, projection) in enumerate(children):
        if projection:
            body.append(projection)
        elif child.key == "limit":
            body.append(dlc_limit(text, child))
        elif child.key in {"else_if", "else"} and any(value for _, value in children[index + 1:]):
            # An empty branch ahead of another branch must still short-circuit it.
            limit = next((limit for limit in child.children if limit.key == "limit"), None)
            body.append(render(child.key, dlc_limit(text, limit) if limit else ""))
    return render(key, "\n".join(body))


def old_tech_spans(nodes):
    for node in nodes:
        stamp = date(node.key)
        if node.key == "set_technology":
            yield node.start, node.end
        elif node.key in BRANCHES or (stamp and stamp <= START):
            yield from old_tech_spans(node.children)


def read_history(folder, tag):
    matches = sorted(folder.glob(f"{tag} - *.txt"))
    if len(matches) > 1:
        raise ValueError(f"Several history files for {tag}: {matches}")
    return matches[0] if matches else None


def rewrite_history(path, prototype, body):
    raw = path.read_bytes()
    text = raw.decode("utf-8-sig")
    newline = "\r\n" if "\r\n" in text else "\n"
    text = re.sub(r"(?m)^" + re.escape(BEGIN) + r"[^\n]*\n[\s\S]*?^" + re.escape(END) + r"\r?\n(?:\r?\n)?",
                  "", text)
    supplemental = [anchor.span() for anchor in AIR_BLOCK.finditer(text)]
    tech_spans = [(start, end) for start, end in old_tech_spans(blocks(text))
                  if not any(left <= start < right for left, right in supplemental)]
    text = cut(text, tech_spans)
    # Keep the generated grants before the exported equipment setup uses them.
    capital = re.search(r"(?m)^\s*capital\s*=\s*\d+[^\n]*(?:\n|$)", text)
    offset = capital.end() if capital else 0
    generated = "\n".join((BEGIN, f"# 1936 prototype: {prototype or 'minimum'}", body, END, "", ""))
    prefix = text[:offset]
    if prefix and not prefix.endswith("\n"):
        prefix += newline
    result = prefix + generated.replace("\n", newline) + text[offset:]
    bom = b"\xef\xbb\xbf" if raw.startswith(b"\xef\xbb\xbf") else b""
    path.write_bytes(bom + result.encode("utf-8"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mod", type=Path, default=Path(L.DEFAULT_MOD))
    parser.add_argument("--game", type=Path, default=GAME)
    args = parser.parse_args()
    lore_to_tag = {lore: tag for tag, lore in L.load_mod(args.mod)["tag2lore"].items()}
    targets = {lore_to_tag[lore]: prototype for lore, prototype in PROTOTYPES.items()}
    targets.update({tag: "PRC" if tag == "X06" else "CHI" for tag in KYT})
    targets["X10"] = "MON"
    source_folder = args.game / "history/countries"
    if not source_folder.is_dir():
        parser.error(f"Vanilla country histories missing: {source_folder}")

    @lru_cache(maxsize=None)
    def vanilla_techs(tag):
        file = read_history(source_folder, tag)
        if file:
            text = file.read_text(encoding="utf-8-sig")
            projected = [project_techs(text, node) for node in blocks(text)]
            projected = "\n".join(part for part in projected if part)
            if projected:
                return projected
        print(f"techs: vanilla {tag} has no 1936 grants; infantry weapons only")
        return MINIMUM

    target_folder = args.mod / "history/countries"
    updates = []
    for tag, prototype in sorted(targets.items()):
        file = read_history(target_folder, tag)
        if not file:
            raise ValueError(f"No mod country history for {tag}: {target_folder}")
        updates.append((file, prototype, vanilla_techs(prototype) if prototype else MINIMUM))
    for file, prototype, techs in updates:
        rewrite_history(file, prototype, techs)
    print("techs: " + ", ".join(f"{tag}←{prototype or 'minimum'}" for tag, prototype in sorted(targets.items())))


if __name__ == "__main__":
    main()
