"""Add Kytai's foreign-troop defence branch after the generic tree is built."""
import argparse
import re
from pathlib import Path

import kytai_irakut_data as D
import lore_data as L

parser = argparse.ArgumentParser()
parser.add_argument('--mod', default=L.DEFAULT_MOD)
args = parser.parse_args()
mod = Path(args.mod)
tags = tuple(D.KYT)
states = sorted(s for _, _, ids in D.KYT.values() for s in ids)
assert len(states) == len(set(states)) == 58

def write(path, content):
    target = mod / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding='utf-8', newline='\n')

tag_filter = 'OR = { ' + ' '.join('tag = ' + tag for tag in tags) + ' }'
# divisions_in_state counts divisions belonging to the country in scope. It
# therefore also detects friendly foreign forces, as requested by the author.
foreign_filter = ' '.join('NOT = { tag = ' + tag + ' }' for tag in tags)
state_checks = '\n'.join(f'                divisions_in_state = {{ state = {sid} size > 0 }}' for sid in states)
trigger = ('ktits_kytai_foreign_divisions = {\n    any_other_country = {\n        '
           + foreign_filter + '\n        OR = {\n' + state_checks + '\n        }\n    }\n}\n')
write('common/scripted_triggers/ktits_kytai_defence.txt', trigger)

# id, name, description, position, prerequisites, duration, reward
focuses = [
 ('intrusion', 'Чужие войска на нашей земле', 'Вестовые сообщают о чужих знамёнах в городах и на дорогах Кытая.', 114, 0, [], 35, 'add_war_support = 0.05'),
 ('council', 'Созвать совет обороны', 'Командиры и представители областей собираются обсудить защиту страны.', 114, 1, ['intrusion'], 35, 'add_political_power = 50'),
 ('supply', 'Укрепить линии снабжения', 'Железнодорожники и местные власти готовят пути для обороняющихся.', 112, 2, ['council'], 35, 'add_timed_idea = { idea = ktits_kytai_defence_sp_supply days = 365 }'),
 ('volunteers', 'Призвать добровольцев', 'Жители записываются в части, чтобы защищать свои дома.', 116, 2, ['council'], 35, 'add_manpower = 10000'),
 ('plan', 'Общий план обороны', 'Части на разных участках получают единые указания и связь.', 114, 3, ['supply', 'volunteers'], 70, 'add_timed_idea = { idea = ktits_kytai_defence_sp_plan days = 365 }'),
 ('liberate', 'Освободить родную землю', 'Солдаты получают приказ вернуть города и дороги страны.', 114, 4, ['plan'], 70, 'add_timed_idea = { idea = ktits_kytai_defence_sp_liberate days = 365 }'),
]
begin, end = '# KTITS_KYTAI_DEFENCE_BEGIN', '# KTITS_KYTAI_DEFENCE_END'
blocks = [begin]
loc = [('ktits_kytai_foreign_divisions', 'На территории Кытая находятся иностранные сухопутные дивизии.')]
for key, name, desc, x, y, prereqs, days, reward in focuses:
    fid = 'ktits_kytai_defence_' + key
    block = [f'\tfocus = {{\n\t\tid = {fid}', '\t\ticon = GFX_goal_generic_defence']
    for pre in prereqs:
        block.append(f'\t\tprerequisite = {{ focus = ktits_kytai_defence_{pre} }}')
    if not prereqs:
        block.append(f'\t\tallow_branch = {{ {tag_filter} }}')
    block.extend([f'\t\tx = {x}\n\t\ty = {y}\n\t\tcost = {days // 7}',
                  '\t\tavailable = { ktits_kytai_foreign_divisions = yes }',
                  '\t\tcancel_if_invalid = yes\n\t\tcontinue_if_invalid = no',
                  '\t\tai_will_do = { factor = 5 }',
                  f'\t\tcompletion_reward = {{ {reward} }}', '\t}'])
    blocks.append('\n'.join(block))
    loc.extend([(fid, name), (fid + '_desc', desc)])
blocks.append(end)
tree = mod / 'common/national_focus/generic.txt'
text = tree.read_text(encoding='utf-8-sig')
text = re.sub(r'\s*' + re.escape(begin) + r'.*?' + re.escape(end), '', text, flags=re.S)
pos = text.rindex('}')
tree.write_text(text[:pos].rstrip() + '\n\n' + '\n\n'.join(blocks) + '\n' + text[pos:], encoding='utf-8-sig', newline='\n')

ideas = [
 ('supply', 'Оборонные пути', 'Дорожные бригады работают под руководством совета обороны.', 'production_speed_infrastructure_factor', 0.1),
 ('plan', 'Общий план обороны', 'Связь между штабами помогает частям удерживать свои позиции.', 'army_defence_factor', 0.05),
 ('liberate', 'Приказ об освобождении', 'Подразделения готовят наступление на занятые чужими войсками города.', 'planning_speed', 0.05),
]
idea_text = 'ideas = {\n country = {\n'
for key, name, desc, modifier, value in ideas:
    iid = 'ktits_kytai_defence_sp_' + key
    idea_text += f'  {iid} = {{ picture = generic_research_bonus allowed = {{ always = no }} removal_cost = -1 modifier = {{ {modifier} = {value} }} }}\n'
    loc.extend([(iid, name), (iid + '_desc', desc)])
idea_text += ' }\n}\n'
write('common/ideas/ktits_kytai_defence.txt', idea_text)
L.write_yml(str(mod / 'localisation/russian/ktits_kytai_defence_l_russian.yml'), 'russian', loc)
L.write_yml(str(mod / 'localisation/english/ktits_kytai_defence_l_english.yml'), 'english', [(key, L.translit(value)) for key, value in loc])
print(f'Kytai defence: {len(focuses)} focuses; {len(states)} states')
