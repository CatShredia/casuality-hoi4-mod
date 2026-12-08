"""Restore pre-export borders or apply the starting Kytai split and existing enclaves."""
import argparse
import colorsys
import re
import shutil
from pathlib import Path

import kytai_irakut_data as D
import lore_data as L
from musi_enclave_data import FORMER_ENCLAVES, MUSI_ENCLAVES

ap = argparse.ArgumentParser()
ap.add_argument('--mod', default=L.DEFAULT_MOD)
ap.add_argument('--restore', action='store_true')
a = ap.parse_args()
M = Path(a.mod)
tags_file = M / 'common/country_tags/02_countries.txt'
states_dir = M / 'history/states'
backup_dir = L.REPO / 'no_commit/temp/backup_kytai_start'
land_oobs = ('AFR_1936.txt', 'AFR_1936_nsb.txt')
naval_oobs = ('AFR_1936_naval.txt', 'AFR_1936_naval_mtg.txt')
puppets_begin = '# KTITS_KYTAI_STARTING_SUBJECTS_BEGIN'
puppets_end = '# KTITS_KYTAI_STARTING_SUBJECTS_END'
division_block = re.compile(r'(?ms)^[ \t]*division\s*=\s*\{[^{}]*?^[ \t]*\}')
template_block = re.compile(r'(?ms)^division_template\s*=\s*\{.*?^\}')

def state_path(sid):
    p = states_dir / f'{sid}.txt'
    assert p.is_file(), f'missing state {sid}; map changed, review starting borders'
    return p

def replace_owner(sid, permitted, owner):
    p = state_path(sid)
    raw = p.read_bytes()
    text = raw.decode('utf-8-sig')
    m = re.search(r'(?m)^(\s*owner\s*=\s*)(\w+)', text)
    assert m and m.group(2) in permitted, f'{sid}: unexpected owner {m.group(2) if m else None}'
    text = text[:m.start(2)] + owner + text[m.end(2):]
    p.write_bytes((b'\xef\xbb\xbf' if raw.startswith(b'\xef\xbb\xbf') else b'') + text.encode('utf-8'))

def starting_morale(tag):
    if tag not in D.KYTAI_STARTING_MORALE:
        return ''
    stability, war_support = D.KYTAI_STARTING_MORALE[tag]
    return f'set_stability = {stability:.2f}\nset_war_support = {war_support:.2f}\n'

def partition_land_oob(source, province_owners):
    head, marker, tail = source.partition('units = {')
    assert marker, 'Kytai OOB is missing its units block'
    templates = template_block.findall(head)
    assert templates, 'Kytai OOB is missing division templates'
    divisions = {tag: [] for tag in D.KYT}
    matches = list(division_block.finditer(tail))
    assert matches and len(matches) == len(re.findall(r'(?m)^\s*division\s*=\s*\{', tail)), 'Kytai OOB has an unsupported division block'
    moved = set()
    parent_last_division = None
    for match in matches:
        block = match.group()
        location = re.search(r'\blocation\s*=\s*(\d+)', block)
        assert location, 'Kytai division has no starting province'
        province = int(location.group(1))
        assert province in province_owners, f'Kytai division province {province} is outside the split'
        owner = province_owners[province]
        divisions[owner].append(block)
        if owner != 'AFR':
            moved.add(match.start())
        else:
            parent_last_division = match.start()
    assert parent_last_division is not None, 'Kytai OOB is missing AFR divisions'
    parent_reserves = []
    for tag, (city, infantry, militia) in D.KYTAI_RESERVES.items():
        reserves = []
        for locations, template, equipment in ((infantry, 'Infantry Division', 0.8),
                                                (militia, 'Militia Division', 0.75)):
            assert f'name = "{template}"' in head, f'Kytai OOB is missing {template}'
            for province in locations:
                assert province_owners.get(province) == tag, f'{tag}: reserve province {province} is outside starting territory'
                reserves.append(
                    f'\tdivision = {{\n'
                    f'\t\tname = "{len(reserves) + 1}-я дивизия резерва {city}"\n'
                    f'\t\tlocation = {province}\n'
                    f'\t\tdivision_template = "{template}"\n'
                    '\t\tstart_experience_factor = 0.1\n'
                    f'\t\tstart_equipment_factor = {equipment}\n'
                    '\t}'
                )
        if tag == 'AFR':
            parent_reserves = reserves
        else:
            divisions[tag].extend(reserves)

    def retain_parent_division(match):
        if match.start() in moved:
            return ''
        if match.start() == parent_last_division:
            return '\n'.join((match.group(), *parent_reserves))
        return match.group()

    generated = {
        tag: '\n\n'.join(templates) + '\n\nunits = {\n' + '\n'.join(divisions[tag]) + '\n}\n'
        for tag in extra_tags
    }
    generated['AFR'] = head + marker + division_block.sub(retain_parent_division, tail)
    return generated

extra_tags = set(D.KYT) - {'AFR'}
if a.restore:
    previously_split = bool(re.search(r'(?m)^X01\s*=', tags_file.read_text(encoding='utf-8-sig')))
    if previously_split:
        for filename in (*land_oobs, *naval_oobs):
            src = backup_dir / filename
            assert src.exists(), f'missing original unit backup {src}'
            shutil.copyfile(src, M / 'history/units' / filename)
    for tag, (_, _, ids) in D.KYT.items():
        for sid in ids:
            replace_owner(sid, {'AFR', tag}, 'AFR')
    for sid, (old, new) in {**D.ENCLAVES, **FORMER_ENCLAVES}.items():
        if sid in MUSI_ENCLAVES and not (states_dir / f'{sid}.txt').exists():
            continue
        replace_owner(sid, {old, new}, old)
    raw = tags_file.read_bytes()
    text = raw.decode('utf-8-sig')
    text = re.sub(r'(?m)^X0[1-9]\s*=\s*"countries/X0[1-9]\.txt"\s*\r?\n?', '', text)
    tags_file.write_bytes((b'\xef\xbb\xbf' if raw.startswith(b'\xef\xbb\xbf') else b'') + text.encode('utf-8'))
    print('starting borders restored for population and post-export generators')
    raise SystemExit

info = L.load_mod(M)
actual = {sid for sid, st in info['states'].items() if st['owner'] == 'AFR'}
expected = {sid for _, _, ids in D.KYT.values() for sid in ids}
assert len(expected) == sum(len(ids) for _, _, ids in D.KYT.values()) and actual == expected, f'Kytai states changed: missing={sorted(expected-actual)}, extra={sorted(actual-expected)}'
assert not (extra_tags & set(info['tags'])), 'new X tags already used'
province_owners = {province: tag for tag, (_, _, ids) in D.KYT.items()
                   for sid in ids for province in info['states'][sid]['provs']}
unit_dir = M / 'history/units'
partitions = {
    filename: partition_land_oob((unit_dir / filename).read_text(encoding='utf-8-sig'), province_owners)
    for filename in land_oobs
}
backup_dir.mkdir(parents=True, exist_ok=True)
for filename in (*land_oobs, *naval_oobs):
    src = unit_dir / filename
    assert src.is_file(), f'missing Kytai unit file {src}'
    shutil.copyfile(src, backup_dir / filename)
for sid, (old, _) in D.ENCLAVES.items():
    assert info['states'][sid]['owner'] == old, f'enclave {sid} no longer belongs to {old}'
for tag, (_, _, ids) in D.KYT.items():
    for sid in ids:
        replace_owner(sid, {'AFR'}, tag)
        if tag != 'AFR':
            p = state_path(sid)
            raw = p.read_bytes(); t = raw.decode('utf-8-sig')
            t = re.sub(r'(?m)^\s*add_core_of\s*=\s*X0[1-9]\s*\r?\n', '', t)
            t = re.sub(r'(?m)^(\s*owner\s*=\s*' + tag + r'[^\r\n]*\r?\n)', r'\1\t\tadd_core_of = ' + tag + '\n', t, count=1)
            p.write_bytes((b'\xef\xbb\xbf' if raw.startswith(b'\xef\xbb\xbf') else b'') + t.encode('utf-8'))
for sid, (old, new) in D.ENCLAVES.items():
    replace_owner(sid, {old}, new)

# Give the selected capital victory points their exact city names; generated
# names may already be used elsewhere, so disambiguate those with their IDs.
capital_cities = {4525: 'Тяньчжао', 3237: 'Чжаотай', 3875: 'Юйчжао',
                  3198: 'Сичэн', 2631: 'Шаньцзин', 3436: 'Чжаочэн'}
for lang in ('russian', 'english'):
    p = M / f'localisation/{lang}/victory_points_l_{lang}.yml'
    raw = p.read_bytes()
    text = raw.decode('utf-8-sig')
    for province, ru_name in capital_cities.items():
        name = ru_name if lang == 'russian' else L.translit(ru_name)
        pattern = r'(?m)^(\s*VICTORY_POINTS_(\d+):\d*\s+")([^"\r\n]+)(")'
        def rename(match):
            pid, old = int(match.group(2)), match.group(3)
            new = name if pid == province else f'{name}-{pid}' if old == name else old
            return match.group(1) + new + match.group(4)
        text = re.sub(pattern, rename, text)
    p.write_bytes((b'\xef\xbb\xbf' if raw.startswith(b'\xef\xbb\xbf') else b'') + text.encode('utf-8'))

base = (M / 'common/countries' / f"{info['tags']['AFR']}.txt").read_text(encoding='utf-8-sig')
parent_history, = (M / 'history/countries').glob('AFR - *.txt')
raw = parent_history.read_bytes()
text = raw.decode('utf-8-sig')
text = re.sub(rf'(?ms)^{puppets_begin}\r?\n.*?^{puppets_end}\r?\n?', '', text)
text = re.sub(r'(?m)^set_(?:stability|war_support)[ \t]*=[^\r\n]*\r?\n?', '', text)
puppets = ''.join(f'puppet = {tag}\n' for tag in D.KYTAI_STARTING_SUBJECTS)
text = text.rstrip() + '\n\n' + starting_morale('AFR') + f'{puppets_begin}\n{puppets}{puppets_end}\n'
parent_history.write_bytes((b'\xef\xbb\xbf' if raw.startswith(b'\xef\xbb\xbf') else b'') + text.encode('utf-8'))

color_entries = []
for i, (tag, (name, leader, ids)) in enumerate(D.KYT.items()):
    if tag == 'AFR':
        continue
    cap = max(ids, key=lambda sid: (sum(v for _, v in info['states'][sid]['vps']), info['states'][sid]['manpower']))
    rgb = tuple(round(255*x) for x in colorsys.hsv_to_rgb((0.025 + i*0.095) % 1, 0.48, 0.72))
    color_entries.append(f'{tag} = {{\n\tcolor = rgb {{ {rgb[0]} {rgb[1]} {rgb[2]} }}\n\tcolor_ui = rgb {{ {rgb[0]} {rgb[1]} {rgb[2]} }}\n}}\n')
    text = re.sub(r'color\s*=\s*\{[^}]*\}', 'color = { %d %d %d }' % rgb, base, count=1)
    (M / f'common/countries/{tag}.txt').write_text(text, encoding='utf-8')
    leader_ideology = 'marxism' if tag == 'X06' else 'oligarchism'
    ruling_party = 'communism' if tag == 'X06' else 'neutrality'
    popularity = 'democratic = 10 fascism = 10 communism = 60 neutrality = 20' if tag == 'X06' else 'democratic = 10 fascism = 10 communism = 10 neutrality = 70'
    (M / f'common/characters/{tag}.txt').write_text(f'characters = {{\n\t{tag}_leader = {{\n\t\tname = "{leader}"\n\t\tcountry_leader = {{ ideology = {leader_ideology} traits = {{ }} expire = "1965.1.1.1" id = -1 }}\n\t}}\n\t{tag}_casuality_leader = {{\n\t\tname = "Казуал-Предводитель"\n\t\tcountry_leader = {{ ideology = casuality_ideology traits = {{ }} expire = "1965.1.1.1" id = -1 }}\n\t}}\n}}\n', encoding='utf-8-sig')
    recognition = 'set_country_flag = ktits_kytai_recognized_AFR\n' if tag in D.KYTAI_STARTING_SUBJECTS else ''
    (M / f'history/countries/{tag} - {tag}.txt').write_text(f'capital = {cap}\nset_technology = {{ infantry_weapons = 1 }}\nset_politics = {{ ruling_party = {ruling_party} last_election = "1936.1.1" election_frequency = 48 elections_allowed = no }}\nset_popularities = {{ {popularity} casuality = 0 theology = 0 }}\nrecruit_character = {tag}_leader\nrecruit_character = {tag}_casuality_leader\nadd_ideas = ktits_edu_1\noob = "{tag}_1936"\nif = {{ limit = {{ has_dlc = "No Step Back" }} set_oob = "{tag}_1936_nsb" }}\n' + starting_morale(tag) + recognition, encoding='utf-8')
    for d in ('gfx/flags', 'gfx/flags/medium', 'gfx/flags/small'):
        shutil.copyfile(M / d / 'AFR.tga', M / d / f'{tag}.tga')
    for lang in ('russian', 'english'):
        p = M / f'localisation/{lang}/countries_l_{lang}.yml'
        raw = p.read_bytes(); t = raw.decode('utf-8-sig')
        t = re.sub(r'(?m)^\s*' + tag + r'(?:_\w+)?:\d*[^\r\n]*\r?\n', '', t)
        nm = name if lang == 'russian' else L.translit(name)
        t = t.rstrip() + '\n' + ''.join(f' {tag}_{group}{suffix}:0 "{nm}"\n' for group in ('fascism','communism','neutrality','democratic','casuality','theology') for suffix in ('', '_DEF', '_ADJ'))
        t += f' {tag}:0 "{nm}"\n {tag}_DEF:0 "{nm}"\n {tag}_ADJ:0 "{nm}"\n'
        p.write_bytes(b'\xef\xbb\xbf' + t.encode('utf-8'))

for filename, by_tag in partitions.items():
    for tag, text in by_tag.items():
        (unit_dir / filename.replace('AFR', tag, 1)).write_text(text, encoding='utf-8')

# AFR retains its fleet and air OOBs.
parent_provinces = {province for province, owner in province_owners.items() if owner == 'AFR'}
home_port = 3057
assert home_port in parent_provinces
for filename in naval_oobs:
    p = unit_dir / filename
    t = p.read_text(encoding='utf-8-sig')
    t = re.sub(r'(\b(?:naval_base|location)\s*=\s*)(\d+)', lambda m: m.group(1) + (m.group(2) if int(m.group(2)) in parent_provinces else str(home_port)), t)
    p.write_text(t, encoding='utf-8')

for rel in ('common/names/00_names.txt', 'portraits/998_scientist_portraits.txt'):
    p = M / rel
    if not p.exists():
        continue
    raw = p.read_bytes(); t = raw.decode('utf-8-sig')
    t = re.sub(r'(?ms)^X0[1-9] = \{\n.*?^\}[ \t]*\n?', '', t.replace('\r\n', '\n'))
    m = re.search(r'(?ms)^AFR = \{\n.*?^\}[ \t]*(?:\n|$)', t)
    if m:
        t = t.rstrip() + '\n' + ''.join(re.sub(r'^AFR', tag, m.group(0)) for tag in sorted(extra_tags))
    p.write_bytes((b'\xef\xbb\xbf' if raw.startswith(b'\xef\xbb\xbf') else b'') + t.encode('utf-8'))

colors = M / 'common/countries/colors.txt'
raw = colors.read_bytes(); t = raw.decode('utf-8-sig').replace('\r\n', '\n')
t = re.sub(r'(?ms)^X0[1-9] = \{.*?^\}[ \t]*\n?', '', t)
colors.write_bytes((b'\xef\xbb\xbf' if raw.startswith(b'\xef\xbb\xbf') else b'') + (t.rstrip() + '\n' + ''.join(color_entries)).encode('utf-8'))

with tags_file.open('a', encoding='utf-8', newline='\n') as f:
    f.write('\n' + ''.join(f'{tag} = "countries/{tag}.txt"\n' for tag in sorted(extra_tags)))
print('Kytai split:', {tag: ids for tag, (_, _, ids) in D.KYT.items()})
print('Irakut transferred:', D.ENCLAVES)
