"""Install the generated Ktits art after the content and focus generators."""
import argparse
import re
import random
import shutil
from pathlib import Path

from PIL import Image
from fix_vanilla_leftovers import parse
from focus_graphics import shine
import lore_data as L

SRC = L.REPO / 'gfx_src/ktits_art'
EVENTS = {
    'ktits_tmr_events': {1: 'event_ghi_morning_brief', 2: 'event_ghi_republic_aid', 3: 'event_ghi_imperium_oath', 4: 'event_ghi_republic_terms', 5: 'event_ghi_republic_terms'},
    'ktits_soy_events': {1: 'event_wrm_parliament_raf', 2: 'event_wrm_oath', 3: 'event_wrm_throne', 4: 'event_wrm_soviet_crisis', 5: 'event_wrm_musi_ports', 6: 'event_wrm_foreign_council', 7: 'event_wrm_foreign_council'},
    'ktits_fdp_events': {1: 'event_dos_first_signatures', 2: 'event_dos_border_pact', 3: 'event_dos_border_pact', 4: 'event_dos_border_pact'},
    'ktits_kytai': {1: 'event_kytai_headquarters', 2: 'event_kytai_delegates'},
    'ktits_csk_events': {1: 'event_csk_start', 4: 'event_csk_soviet_aid', 5: 'event_csk_soviet_aid', 6: 'event_csk_soviet_aid'},
    'ktits_clb_events': {1: 'event_clb_furnaces', 2: 'event_clb_soviet_treaty'},
    'ktits_trv_events': {2: 'event_trv_trade', 3: 'event_trv_trade'},
    'ktits_irakut_paths': {23: 'event_irakut_independence', 43: 'event_irakut_independence'},
}
FOCUSES = dict(zip(
    ['ktits_tmr_world', 'ktits_tmr_republic', 'ktits_tmr_imperium', 'ktits_tmr_equal', 'ktits_soy_dem', 'ktits_soy_npt', 'ktits_soy_red', 'ktits_soy_kaz', 'ktits_soy_tech', 'ktits_fdp_session', 'ktits_fdp_compacts'],
    ['goal_ghi_world', 'goal_ghi_republic', 'goal_ghi_imperium', 'goal_ghi_equal', 'goal_wrm_democracy', 'goal_wrm_npt', 'goal_wrm_revolution', 'goal_wrm_throne', 'goal_wrm_technocracy', 'goal_dos_chambers', 'goal_dos_compacts']))
IDEAS = {'ktits_tmr_madness': 'idea_ghi_madness', 'ktits_tmr_party_power': 'idea_ghi_party_power', 'ktits_soy_peaceful': 'idea_wrm_peaceful', **{f'ktits_soy_{k}': 'idea_wrm_mandate' for k in ('low', 'medium', 'high')}, 'ktits_fdp_low': 'idea_dos_paperwork', 'ktits_fdp_middle': 'idea_dos_paperwork', 'ktits_fdp_high': 'idea_dos_paperwork', 'ktits_fdp_works_idea': 'idea_dos_mandates'}
HEADERS = {'ktits_tmr_unrest': 'header_ghi_unrest', 'ktits_soy_parliament': 'header_wrm_parliament', 'ktits_fdp_parliament': 'header_dos_chambers'}
PORTRAITS = {'GHI_Pablose_Morina': 'portrait_ghi_akhtyamov', 'ktits_tmr_civil_leader': 'portrait_ghi_akhtyamov_republic', 'ktits_tmr_red_leader': 'portrait_ghi_akhtyamov_equal', 'WRM_Leon_Monte': 'portrait_wrm_yefimov', 'ktits_soy_npt_chair': 'portrait_wrm_npt_chair', 'ktits_soy_red_chair': 'portrait_wrm_red_chair', 'ktits_soy_kaz_chair': 'portrait_wrm_kaz_regent', 'ktits_soy_kaz_ruler': 'portrait_wrm_kaz_ruler', 'ktits_soy_tech_chair': 'portrait_wrm_tech_chair', 'DOS_Ebramir_Bazeh': 'portrait_dos_bagautdinov'}


def edit(path, transform):
    raw = path.read_bytes()
    text = raw.decode('utf-8-sig')
    result = transform(text)
    if result != text:
        path.write_bytes((b'\xef\xbb\xbf' if raw.startswith(b'\xef\xbb\xbf') else b'') + result.encode('utf-8'))


def set_portrait(text, key, name, kind):
    nodes = parse(text)
    matching = [n for n in nodes if n[0] == key and n[4] == 'characters']
    if len(matching) != 1:
        raise ValueError(f'Character {key} appears {len(matching)} times')
    _, start, opening, end, _, _ = matching[0]
    body = text[opening + 1:end - 1]
    children = [n for n in parse(body) if n[0] == 'portraits' and n[5] == 0]
    block = f'\n portraits = {{ {kind} = {{ large = "gfx/leaders/ktits/{name}.png" small = "gfx/leaders/ktits/{name}_small.png" }} }}\n'
    if children:
        n = children[0]
        inner = body[n[2] + 1:n[3] - 1]
        roles = [r for r in parse(inner) if r[0] == kind and r[5] == 0]
        role = f'{kind} = {{ large = "gfx/leaders/ktits/{name}.png" small = "gfx/leaders/ktits/{name}_small.png" }}'
        if roles:
            r = roles[0]
            inner = inner[:r[1]] + role + inner[r[3]:]
        else:
            inner += '\n' + role + '\n'
        body = body[:n[2] + 1] + inner + body[n[3] - 1:]
    else:
        body = block + body
    return text[:opening + 1] + body + text[end - 1:]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--mod', default=L.DEFAULT_MOD)
    mod = Path(parser.parse_args().mod)
    sprites = []
    for path in SRC.glob('*.png'):
        name = path.stem
        if name.startswith(('portrait_', 'general_')):
            folder = mod / 'gfx/leaders/ktits'
            folder.mkdir(parents=True, exist_ok=True)
            with Image.open(path) as im:
                im.convert('RGB').save(folder / path.name)
                im.convert('RGB').resize((38, 51), Image.Resampling.LANCZOS).save(folder / f'{name}_small.png')
            continue
        if name.startswith('event_'):
            folder, sprite = 'gfx/event_pictures', f'GFX_report_event_ktits_{name}'
        elif name.startswith('goal_'):
            folder, sprite = 'gfx/interface/goals', f'GFX_goal_ktits_{name}'
        elif name.startswith('idea_'):
            folder, sprite = 'gfx/interface/ideas', f'GFX_idea_ktits_{name}'
        elif name.startswith('header_'):
            folder, sprite = 'gfx/interface/ktits', f'GFX_decision_cat_picture_ktits_{name}'
        else:
            continue
        dest = mod / folder / f'ktits_art_{name}.png'
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, dest)
        texture = dest.relative_to(mod).as_posix()
        sprites.append(f' spriteType = {{ name = "{sprite}" texturefile = "{texture}" }}\n')
        if name.startswith('goal_'):
            sprites.append(shine(sprite, texture))
    (mod / 'interface/ktits_new_art.gfx').write_text('spriteTypes = {\n' + ''.join(sprites) + '}\n', encoding='utf-8')

    for path in (mod / 'events').glob('ktits_*.txt'):
        def patch_events(text):
            nodes = [node for node in parse(text) if node[0] in ('country_event', 'news_event', 'state_event') and node[5] == 0]
            for node in reversed(nodes):
                opening, end = node[2], node[3]
                body = text[opening + 1:end - 1]
                match = re.search(r'\bid\s*=\s*(ktits_\w+)\.(\d+)\b', body)
                if not match:
                    continue
                name = EVENTS.get(match.group(1), {}).get(int(match.group(2)))
                if not name:
                    continue
                picture = f'picture = GFX_report_event_ktits_{name}'
                if re.search(r'\bpicture\s*=\s*\w+', body):
                    body = re.sub(r'\bpicture\s*=\s*\w+', picture, body, count=1)
                else:
                    body = f'\n {picture}\n' + body
                text = text[:opening + 1] + body + text[end - 1:]
            return text
        edit(path, patch_events)
    for path in (mod / 'common/national_focus').glob('*.txt'):
        def patch_focuses(text):
            for key, name in FOCUSES.items():
                text = re.sub(rf'(\bid\s*=\s*{key}\b\s*\n\s*icon\s*=\s*)\w+', rf'\g<1>GFX_goal_ktits_{name}', text)
            return text
        edit(path, patch_focuses)
    for path in (mod / 'common/ideas').glob('*.txt'):
        def patch_ideas(text):
            for key, name in IDEAS.items():
                text = re.sub(rf'(\b{key}\s*=\s*\{{\s*picture\s*=\s*)\w+', rf'\g<1>ktits_{name}', text)
            return text
        edit(path, patch_ideas)
    for path in (mod / 'common/decisions/categories').glob('ktits_*.txt'):
        def patch_headers(text):
            for key, name in HEADERS.items():
                text = re.sub(rf'(\b{key}\s*=\s*\{{)', rf'\1 picture = GFX_decision_cat_picture_ktits_{name}', text, count=1) if not re.search(rf'{key}\s*=\s*\{{\s*picture\s*=', text) else text
            return text
        edit(path, patch_headers)
    characters = mod / 'common/characters'
    for key, name in PORTRAITS.items():
        matches = [p for p in characters.glob('*.txt') if re.search(rf'\b{key}\s*=\s*\{{', p.read_text(encoding='utf-8-sig'))]
        if len(matches) != 1:
            raise ValueError(f'{key}: found in {len(matches)} files')
        edit(matches[0], lambda t: set_portrait(t, key, name, 'civilian'))
    tags = {v: k for k, v in L.load_mod(mod)['tag2lore'].items()}
    travel = characters / f"{tags['TRV']}.txt"
    text = travel.read_text(encoding='utf-8-sig')
    leaders = [n[0] for n in parse(text) if n[4] == 'characters' and 'country_leader' in text[n[2]:n[3]]]
    if leaders:
        edit(travel, lambda t: set_portrait(t, leaders[0], 'portrait_trv_leader', 'civilian'))
    for tag in ('GHI', 'WRM', 'DOS'):
        file = characters / f'{tag}.txt'
        text = file.read_text(encoding='utf-8-sig')
        generals = [n[0] for n in parse(text) if n[4] == 'characters' and re.search(r'\b(?:corps_commander|field_marshal)\s*=\s*\{', text[n[2]:n[3]])]
        for i, key in enumerate(generals):
            name = f'general_{tag.lower()}_p{i % 4 + 1}'
            edit(file, lambda t: set_portrait(t, key, name, 'army'))
        print(f'{tag}: {len(generals)} generals assigned')
    # Install every generated variant and assign available leaders by ideology.
    pool = L.REPO / 'gfx_src/portraits/pools'
    ideology_file = mod / 'common/ideologies/00_ideologies.txt'
    ideology_text = ideology_file.read_text(encoding='utf-8-sig')
    groups = ('democratic', 'communism', 'fascism', 'neutrality', 'casuality', 'theology')
    subtype_groups = {}
    for node in parse(ideology_text):
        if node[0] == 'types' and node[4] in groups:
            for child in parse(ideology_text[node[2] + 1:node[3] - 1]):
                if child[0] and child[5] == 0:
                    subtype_groups[child[0]] = node[4]
    for tag in ('MLN', 'AME', 'TEZ'):
        folder = pool / tag
        if not folder.is_dir():
            continue
        for source in sorted(folder.glob('*.png')):
            name = f'portrait_{tag.lower()}_{source.stem}'
            target = mod / 'gfx/leaders/ktits' / f'{name}.png'
            with Image.open(source) as image:
                image.convert('RGB').save(target)
                image.convert('RGB').resize((38, 51), Image.Resampling.LANCZOS).save(target.with_name(f'{name}_small.png'))
        file = characters / f'{tag}.txt'
        text = file.read_text(encoding='utf-8-sig')
        leaders = []
        for node in parse(text):
            if node[4] != 'characters':
                continue
            body = text[node[2] + 1:node[3] - 1]
            roles = [role for role in parse(body) if role[0] == 'country_leader' and role[5] == 0]
            if not roles:
                continue
            role = roles[0]
            ideology = re.search(r'\bideology\s*=\s*(\w+)', body[role[2] + 1:role[3] - 1])
            group = subtype_groups.get(ideology.group(1)) if ideology else None
            if group:
                leaders.append((node[0], group))
        group_counts = {group: 0 for group in groups}
        for key, group in leaders:
            group_counts[group] += 1
            variant = (group_counts[group] - 1) % 4 + 1
            name = f'portrait_{tag.lower()}_{group}_{variant}'
            if not (folder / f'{group}_{variant}.png').is_file():
                raise FileNotFoundError(f'Missing portrait: {tag} {group} {variant}')
            edit(file, lambda current: set_portrait(current, key, name, 'civilian'))
        print(f'{tag}: installed portrait pool; assigned {len(leaders)} country leaders')
    # The eight provincial generals are the civilian leaders of their states.
    kytai_tags = ['X01', 'X02', 'X03', 'X04', 'X05', 'X07', 'X08', 'X09']
    kytai_portraits = [f'portrait_kytai_general_{i}' for i in range(1, 9)]
    if all((SRC / f'{name}.png').is_file() for name in kytai_portraits):
        random.Random(20261209).shuffle(kytai_portraits)
        for tag, name in zip(kytai_tags, kytai_portraits):
            file = characters / f'{tag}.txt'
            edit(file, lambda text: set_portrait(text, f'{tag}_leader', name, 'civilian'))
        print('Kytai: assigned eight provincial general portraits')
    print(f'new art: {len(sprites)} sprite definitions')


if __name__ == '__main__':
    main()




