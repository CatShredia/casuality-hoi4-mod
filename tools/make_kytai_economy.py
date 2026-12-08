"""Generate the common Kytai economic recovery branch and starting spirits."""
import argparse
import re
from pathlib import Path

import kytai_irakut_data as D
from kytai_focus_data import ECONOMY_FACTORIES, UNITY_FACTORIES
import lore_data as L

parser = argparse.ArgumentParser()
parser.add_argument('--mod', default=L.DEFAULT_MOD)
mod = Path(parser.parse_args().mod)

def write(path, text):
    target = mod / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding='utf-8', newline='\n')

for tag in D.KYT:
    histories = list((mod / 'history/countries').glob(f'{tag} - *.txt'))
    assert len(histories) == 1, (tag, histories)
    p = histories[0]
    raw = p.read_bytes()
    t = raw.decode('utf-8-sig')
    t = re.sub(r'(?m)^\s*add_ideas\s*=\s*ktits_kytai_econ_disrupted\s*\r?\n', '\n', t)
    p.write_bytes((b'\xef\xbb\xbf' if raw.startswith(b'\xef\xbb\xbf') else b'') + (t.rstrip() + '\nadd_ideas = ktits_kytai_econ_disrupted\n').encode('utf-8'))

spirits = [
    ('disrupted', -0.10, -0.10, 'Прежние цепочки поставок проходят через новые границы. Строители ждут материалы, а заводы — запчасти и распоряжения.'),
    ('surveyed', -0.08, -0.10, 'По итогам обследования строители направляют запасы туда, где они нужнее всего. Заводам всё ещё не хватает материалов.'),
    ('roads', -0.05, -0.10, 'Дорожные бригады восстанавливают связь между городами, но строителям и заводам всё ещё не хватает материалов.'),
    ('supplies', 0.0, -0.10, 'Строители получают материалы вовремя, однако заводы пока ожидают новых соглашений о поставках.'),
]
idea_source = 'ideas = {\n country = {\n'
loc = []
for suffix, construction, output, spirit_desc in spirits:
    iid = 'ktits_kytai_econ_' + suffix
    idea_source += f'  {iid} = {{ picture = generic_research_bonus allowed = {{ always = no }} removal_cost = -1 modifier = {{ production_speed_buildings_factor = {construction} industrial_capacity_factory = {output} }} }}\n'
    loc.extend([(iid, 'Разобщённое хозяйство'), (iid + '_desc', spirit_desc)])
idea_source += ' }\n}\n'
write('common/ideas/ktits_kytai_economy.txt', idea_source)

def factory(key):
    return f'set_country_flag = ktits_kytai_factory_{key} ktits_kytai_build_{key} = yes'

stages = [
    ('factories', None, 'Снимает национальный дух «Разобщённое хозяйство».'),
    ('supply', 'supplies', 'Снимает штраф к скорости строительства. Штраф к выпуску военных заводов остаётся −10 %.'),
    ('roads', 'roads', 'Уменьшает штраф к скорости строительства до −5 %.'),
    ('survey', 'surveyed', 'Уменьшает штраф к скорости строительства до −8 %.'),
]
stage_tooltips = {stage: f'ktits_kytai_economy_{stage}_tt' for stage, _, _ in stages}
loc.extend((stage_tooltips[stage], tooltip) for stage, _, tooltip in stages)

def factory_reward(key):
    fid = 'ktits_kytai_economy_' + key
    kind = 'фабрику' if ECONOMY_FACTORIES[key] == 'industrial_complex' else 'военный завод'
    loc.append((fid + '_tt', f'Строит 1 {kind} в подконтрольном собственном штате. При отсутствии места строительство откладывается.'))
    return f'custom_effect_tooltip = {fid}_tt\n\t\t\thidden_effect = {{ {factory(key)} }}'

# id, title, description, x, y, parent, days, effect
focuses = [
    ('survey', 'Обследовать хозяйство', 'Чиновники переписывают склады, фабрики и повреждённые дороги.', 124, 0, None, 35, 'add_political_power = 25'),
    ('roads', 'Восстановить дороги', 'Дорожные бригады вновь связывают города, разделённые распадом.', 124, 1, 'survey', 70, ''),
    ('supply', 'Наладить снабжение строек', 'Строители получают материалы по единому расписанию.', 124, 2, 'roads', 70, ''),
    ('factories', 'Упорядочить заводские поставки', 'Предприятия согласовывают поставки сырья и инструментов.', 124, 3, 'supply', 70, ''),
    ('civilian', 'Гражданские мастерские', 'Мастерские выпускают материалы для восстановления городов.', 122, 4, 'factories', 70, factory_reward('civilian')),
    ('districts', 'Промышленные округа', 'Несколько городов объединяют производство и транспортные заказы.', 122, 5, 'civilian', 70, factory_reward('districts') + '\n\t\t\tadd_stability = 0.03'),
    ('military', 'Снаряжение для армии', 'Военные размещают первые заказы на местных предприятиях.', 126, 4, 'factories', 70, factory_reward('military')),
    ('expansion', 'Расширение производств', 'Новые линии увеличивают выпуск армейского снаряжения.', 126, 5, 'military', 70, factory_reward('expansion') + '\n\t\t\tadd_war_support = 0.03'),
]
begin, end = '# KTITS_KYTAI_ECONOMY_BEGIN', '# KTITS_KYTAI_ECONOMY_END'
blocks = [begin]
tag_filter = 'OR = { ' + ' '.join('tag = ' + tag for tag in D.KYT) + ' }'
for key, name, desc, x, y, pre, days, reward in focuses:
    fid = 'ktits_kytai_economy_' + key
    b = [f'\tfocus = {{\n\t\tid = {fid}', '\t\ticon = GFX_goal_generic_construct_civ_factory']
    if pre:
        b.append(f'\t\tprerequisite = {{ focus = ktits_kytai_economy_{pre} }}')
    else:
        b.append(f'\t\tallow_branch = {{ {tag_filter} }}')
    rewards = [reward] if reward else []
    if key in stage_tooltips:
        rewards.extend((f'custom_effect_tooltip = {stage_tooltips[key]}',
                        f'hidden_effect = {{ ktits_kytai_economy_record_{key} = yes }}'))
    body = '\n\t\t\t'.join(rewards)
    b.extend([f'\t\tx = {x}\n\t\ty = {y}\n\t\tcost = {days // 7}',
              '\t\tai_will_do = { factor = 5 }', f'\t\tcompletion_reward = {{\n\t\t\t{body}\n\t\t}}', '\t}'])
    blocks.append('\n'.join(b))
    loc.extend([(fid, name), (fid + '_desc', desc)])
blocks.append(end)
p = mod / 'common/national_focus/generic.txt'
t = p.read_text(encoding='utf-8-sig')
t = re.sub(r'\s*' + re.escape(begin) + r'.*?' + re.escape(end), '', t, flags=re.S)
idx = t.rindex('}')
p.write_text(t[:idx].rstrip() + '\n\n' + '\n\n'.join(blocks) + '\n' + t[idx:], encoding='utf-8-sig', newline='\n')

# Global flags record each tag's highest recovery stage even if it is annexed.
idea_ids = [f'ktits_kytai_econ_{suffix}' for suffix, *_ in spirits]
stage_effect = ['ktits_kytai_economy_update = {']
for tag in D.KYT:
    stage_effect.append(f' if = {{ limit = {{ tag = {tag} }}')
    for focus, suffix, _ in stages:
        idea = f'ktits_kytai_econ_{suffix}' if suffix else None
        milestone = f'ktits_kytai_economy_{focus}_{tag}'
        keyword = 'if' if focus == 'factories' else 'else_if'
        stage_effect.append(f'  {keyword} = {{ limit = {{ OR = {{ has_completed_focus = ktits_kytai_economy_{focus} has_global_flag = {milestone} }} }}')
        stage_effect.append(f'   set_global_flag = {milestone}')
        for obsolete in idea_ids:
            if obsolete != idea:
                stage_effect.append(f'   if = {{ limit = {{ has_idea = {obsolete} }} remove_ideas = {obsolete} }}')
        if idea:
            stage_effect.append(f'   if = {{ limit = {{ NOT = {{ has_idea = {idea} }} }} add_ideas = {idea} }}')
        stage_effect.append('  }')
    stage_effect.append('  else = {')
    for obsolete in idea_ids[1:]:
        stage_effect.append(f'   if = {{ limit = {{ has_idea = {obsolete} }} remove_ideas = {obsolete} }}')
    stage_effect.append(f'   if = {{ limit = {{ NOT = {{ has_idea = {idea_ids[0]} }} }} add_ideas = {idea_ids[0]} }}')
    stage_effect.append('  }')
    stage_effect.append(' }')
stage_effect.append('}')
for stage, _, _ in stages:
    stage_effect.append(f'ktits_kytai_economy_record_{stage} = {{')
    for tag in D.KYT:
        stage_effect.append(
            f' if = {{ limit = {{ tag = {tag} }} set_global_flag = ktits_kytai_economy_{stage}_{tag} }}')
    stage_effect.extend([' ktits_kytai_economy_update = yes', '}'])
# Emit concrete building types. HOI4 1.20.1 validates free_building_slots
# before it has a value for a scripted-effect parameter in this position.
factory_effects = [
    f"""
ktits_kytai_build_{key} = {{
    if = {{
        limit = {{
            has_country_flag = ktits_kytai_factory_{key}
            any_owned_state = {{
                is_controlled_by = ROOT
                impassable = no
                free_building_slots = {{ building = {kind} size > 0 include_locked = yes }}
            }}
        }}
        random_owned_controlled_state = {{
            limit = {{
                impassable = no
                free_building_slots = {{ building = {kind} size > 0 include_locked = yes }}
            }}
            add_extra_state_shared_building_slots = 1
            add_building_construction = {{ type = {kind} level = 1 instant_build = yes }}
        }}
        clr_country_flag = ktits_kytai_factory_{key}
    }}
}}
"""
    for key, kind in (ECONOMY_FACTORIES | UNITY_FACTORIES).items()
]
write('common/scripted_effects/ktits_kytai_economy.txt', '\n'.join(stage_effect) + '\n' + ''.join(factory_effects))
retry = '\n'.join(f'                ktits_kytai_build_{key} = yes' for key in ECONOMY_FACTORIES)
write('common/on_actions/ktits_kytai_economy.txt', f'''on_actions = {{
    on_daily = {{
        effect = {{
            if = {{
                limit = {{ {tag_filter} }}
                ktits_kytai_economy_update = yes
{retry}
            }}
        }}
    }}
}}
''')
for lang in ('russian', 'english'):
    entries = loc if lang == 'russian' else [(key, L.translit(value)) for key, value in loc]
    L.write_yml(str(mod / f'localisation/{lang}/ktits_kytai_economy_l_{lang}.yml'), lang, entries)
print(f'Kytai economy: {len(focuses)} focuses, {len(D.KYT)} starting spirits')
