"""Audit focus positions in a built mod, including shared-focus descendants.

Usage: python tools/check_focus_layout.py [--mod PATH] [--json PATH]
The audit is static: conditional visibility and game rendering are not evaluated.
"""

import argparse
import json
import re
from collections import defaultdict, deque
from pathlib import Path

from fix_vanilla_leftovers import mask, parse
from lore_data import DEFAULT_MOD


def scalar(text, key):
    match = re.search(rf"\b{re.escape(key)}\s*=\s*([^\s{{}}]+)", mask(text))
    return match.group(1) if match else None


def blocks(text, key, depth=0):
    return [text[start:end] for name, start, _, end, _, level in parse(text)
            if name == key and level == depth]


def focus_data(text, source):
    name = scalar(text, "id")
    parents = [item for group in blocks(text, "prerequisite", 1)
               for item in re.findall(r"\bfocus\s*=\s*(\w+)", mask(group))]
    try:
        x, y = int(scalar(text, "x")), int(scalar(text, "y"))
    except (ValueError, TypeError):
        x, y = None, None
    return {"id": name, "x": x, "y": y, "relative": scalar(text, "relative_position_id"),
            "parents": parents, "conditional": bool(blocks(text, "allow_branch", 1)),
            "source": source}


def audit(mod):
    directory = mod / "common" / "national_focus"
    if not directory.is_dir():
        raise ValueError(f"National focus directory not found: {directory}")
    shared, trees, issues = {}, [], []
    for path in sorted(directory.glob("*.txt")):
        content = path.read_text(encoding="utf-8-sig")
        for body in blocks(content, "shared_focus"):
            node = focus_data(body, path.name)
            if not node["id"] or node["id"] in shared:
                issues.append(f"Missing or duplicate shared focus ID: {node['id']} in {path.name}")
            else:
                shared[node["id"]] = node
        for body in blocks(content, "focus_tree"):
            nodes = [focus_data(item, path.name) for item in blocks(body, "focus", 1)]
            # Mask nested blocks before looking for direct scalar references.
            direct = list(mask(body))
            for _, start, _, end, _, depth in parse(body):
                if depth == 1:
                    direct[start:end] = " " * (end - start)
            refs = re.findall(r"\bshared_focus\s*=\s*(\w+)", "".join(direct))
            trees.append((scalar(body, "id"), path.name, nodes, refs))

    children = defaultdict(set)
    for node in shared.values():
        for parent in node["parents"]:
            children[parent].add(node["id"])

    results = []
    for tree_id, source, direct, refs in trees:
        problems, selected = [], set()
        queue = deque(refs)
        while queue:
            focus_id = queue.popleft()
            if focus_id in selected:
                continue
            if focus_id not in shared:
                problems.append(f"Missing shared focus: {focus_id}")
                continue
            selected.add(focus_id)
            queue.extend(children[focus_id] - selected)
        nodes = {}
        for node in direct + [shared[k] for k in sorted(selected)]:
            if not node["id"] or node["id"] in nodes:
                problems.append(f"Missing or duplicate focus ID: {node['id']}")
            else:
                nodes[node["id"]] = node
        if not nodes:
            problems.append("Tree has no resolved focuses; layout was not checked")

        positions, visiting = {}, set()

        def position(fid):
            if fid in positions:
                return positions[fid]
            if fid in visiting:
                raise ValueError(f"Relative-position cycle at {fid}")
            if fid not in nodes:
                raise ValueError(f"Missing relative-position anchor: {fid}")
            node = nodes[fid]
            if node["x"] is None or node["y"] is None:
                raise ValueError(f"Missing or invalid coordinates: {fid}")
            visiting.add(fid)
            try:
                x, y = node["x"], node["y"]
                if node["relative"]:
                    px, py = position(node["relative"])
                    x, y = x + px, y + py
                positions[fid] = (x, y)
                return x, y
            finally:
                visiting.remove(fid)

        for fid, node in nodes.items():
            try:
                position(fid)
            except ValueError as exc:
                problems.append(str(exc))
            for parent in node["parents"]:
                if parent not in nodes:
                    problems.append(f"Missing prerequisite in assembled tree: {fid} -> {parent}")

        rows = defaultdict(list)
        for fid, (x, y) in positions.items():
            rows[y].append((x, fid))
        overlaps, close = [], []
        for y, row in sorted(rows.items()):
            row.sort()
            for i, (x, fid) in enumerate(row):
                for other_x, other in row[i + 1:]:
                    if other_x - x >= 2:
                        break
                    pair = {"focuses": [fid, other], "positions": [[x, y], [other_x, y]],
                            "conditional": nodes[fid]["conditional"] or nodes[other]["conditional"]}
                    (overlaps if x == other_x else close).append(pair)
        edges = []
        for fid, node in nodes.items():
            for parent in node["parents"]:
                if fid in positions and parent in positions:
                    x, y = positions[fid]
                    px, py = positions[parent]
                    if y <= py or abs(x - px) >= 8 or y - py >= 5:
                        edges.append({"from": parent, "to": fid, "dx": x - px, "dy": y - py})
        results.append({"tree": tree_id, "source": source, "focus_count": len(nodes),
                        "shared_count": len(selected), "problems": sorted(set(problems)),
                        "overlaps": overlaps, "close_pairs": close, "long_or_upward_links": edges,
                        "bounds": ([min(x for x, _ in positions.values()), min(y for _, y in positions.values()),
                                    max(x for x, _ in positions.values()), max(y for _, y in positions.values())]
                                   if positions else None)})
    return {"mod": str(mod), "shared_definitions": len(shared), "issues": issues, "trees": results,
            "limitations": ["Shared descendants are inferred from prerequisites; visibility conditions are not evaluated.",
                            "Pairs and links can include focuses that are never visible together.",
                            "Link crossings and game UI geometry require visual inspection."]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mod", type=Path, default=Path(DEFAULT_MOD))
    parser.add_argument("--json", type=Path, help="Write full JSON report to this path")
    args = parser.parse_args()
    report = audit(args.mod)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Trees: {len(report['trees'])}; shared definitions: {report['shared_definitions']}")
    for tree in report["trees"]:
        print(f"{tree['tree']}: {tree['focus_count']} focuses ({tree['shared_count']} shared), "
              f"overlaps={len(tree['overlaps'])}, close={len(tree['close_pairs'])}, "
              f"long/upward={len(tree['long_or_upward_links'])}, errors={len(tree['problems'])}")
    for issue in report["issues"]:
        print("ERROR:", issue)
    print("Static audit: conditional visibility and in-game rendering require separate review.")
    return int(bool(report["issues"]) or not report["trees"] or any(t["problems"] for t in report["trees"]))


if __name__ == "__main__":
    raise SystemExit(main())
