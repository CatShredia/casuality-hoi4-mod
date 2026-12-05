"""Generate the shared Powder Keg exit and Irakut diplomacy in the generic tree."""
import argparse
import re
from pathlib import Path

import lore_data as L
from make_alliances import FOUND_FACTORIES, GROUPS


BEGIN = "# KTITS IRAKUT DIPLOMACY BEGIN"
END = "# KTITS IRAKUT DIPLOMACY END"
PREFIX = "ktits_irakut_diplomacy"
PICTURE = "GFX_report_event_ktits_casuality"
SPIRIT = "ktits_baku_powder_keg"
PARTNER = "ktits_irakut_partner"
OPEN = "ktits_irakut_join_open"
READY = """has_global_flag = ktits_powder_irakut_closed
ktits_powder_irakut_majority = yes"""


def focus(key, icon, x, y, available, reward, *, prerequisite=None, branch=None):
    pre = f"prerequisite = {{ focus = {prerequisite} }}\n" if prerequisite else ""
    gate = f"allow_branch = {{ {branch} }}\n" if branch else ""
    body = f"""id = {key}
icon = GFX_goal_generic_{icon}
x = {x}
y = {y}
cost = 5
{pre}{gate}available = {{
{available}
}}
cancel_if_invalid = yes
completion_reward = {{
{reward}
}}
ai_will_do = {{ factor = 10 }}
search_filters = {{ FOCUS_FILTER_POLITICAL }}
"""
    return "\tfocus = {\n" + "".join(f"\t\t{line}\n" for line in body.splitlines()) + "\t}\n"


def write(mod, rel, content):
    path = mod / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")


def build(mod):
    tags = {lore: tag for tag, lore in L.load_mod(mod)["tag2lore"].items()}
    soviet, tyamov = tags["SVS"], tags["TMR"]
    regions = "OR = { ktits_powder_irakut_member = yes ktits_powder_baku_member = yes }"
    allowed = f"has_idea = {SPIRIT}\nhas_war = no"
    exit_root = "ktits_powder_stop_offense"
    exit_final = "ktits_powder_non_aggression"
    unite = "ktits_irakut_declare_unification"
    treaty = "ktits_irakut_cooperation"
    join = "ktits_irakut_ask_alliance"
    pact = """any_neighbor_country = {
        has_non_aggression_pact_with = ROOT
        OR = {
            AND = { ktits_powder_irakut_member = yes ROOT = { ktits_powder_irakut_member = yes } }
            AND = { ktits_powder_baku_member = yes ROOT = { ktits_powder_baku_member = yes } }
        }
    }"""
    pact_tooltip = f"custom_trigger_tooltip = {{ tooltip = {PREFIX}_pact_tt\n{pact}\n}}"
    majority_tooltip = f"custom_trigger_tooltip = {{ tooltip = {PREFIX}_majority_tt\n{READY}\n}}"
    partner_live = f"has_variable = {PARTNER}\n    country_exists = var:{PARTNER}"
    leader_can_admit = """is_faction_leader = yes
    ktits_ally_tension_ok = yes
    NOR = {
        ktits_ally_barred = yes
        has_war_with = FROM
        any_allied_country = { has_war_with = FROM }
    }"""
    applicant_ok = f"""{READY}
    is_subject = no
    is_in_faction = no
    NOT = {{ ktits_ally_barred = yes }}
    ktits_irakut_partner_live = yes"""
    holder_in_faction = f"""OR = {{
        tag = var:FROM.{PARTNER}
        is_in_faction_with = var:FROM.{PARTNER}
    }}"""

    def patron(key, tag):
        return f"has_country_flag = ktits_irakut_patron_{key}\n        country_exists = {tag}"

    ideology_match = "\n".join(
        f"        AND = {{ has_government = {group} ROOT = {{ has_government = {group} }} }}"
        for group in GROUPS
    )

    def offer(key, tag):
        return f"""    if = {{
        limit = {{ {patron(key, tag)}
            NOT = {{ has_war_with = {tag} }}
        }}
        set_country_flag = {{ flag = {PREFIX}_offer_pending days = 30 }}
        {tag} = {{ country_event = {{ id = {PREFIX}.1 }} }}
    }}"""

    bloc = "\n".join((
        focus(exit_root, "improve_relations", 114, 6, allowed,
              "add_political_power = 25\nset_country_flag = ktits_powder_negotiating\n"
              f"ktits_powder_cancel_offense = yes\ncustom_effect_tooltip = {PREFIX}_negotiate_tt",
              branch=regions),
        focus(exit_final, "alliance", 114, 7, allowed + "\n" + pact_tooltip,
              "add_stability = 0.05\nktits_powder_leave = yes", prerequisite=exit_root),
        focus(unite, "national_unity", 118, 6, majority_tooltip, "add_stability = 0.05",
              branch=f"OR = {{ ktits_powder_irakut_member = yes ktits_powder_irakut_majority = yes "
                     f"has_completed_focus = {unite} }}"),
        focus(treaty, "improve_relations", 118, 7, majority_tooltip,
              f"add_political_power = 25\ncustom_effect_tooltip = {PREFIX}_invite_tt\n"
              + offer("soviet", soviet) + "\n" + offer("tyamov", tyamov), prerequisite=unite),
        focus(join, "alliance", 118, 8,
              f"{majority_tooltip}\nktits_irakut_alliance_applicant = yes\n"
              "any_other_country = { ktits_irakut_alliance_candidate = yes }",
              f"add_political_power = 25\nset_country_flag = {OPEN}\n"
              f"custom_effect_tooltip = {PREFIX}_join_tt", prerequisite=treaty),
    ))
    generic = mod / "common/national_focus/generic.txt"
    original = generic.read_text(encoding="utf-8", newline="")
    nl = "\r\n" if "\r\n" in original else "\n"
    pattern = rf"(?m)^[ \t]*{re.escape(BEGIN)}\r?\n[\s\S]*?^[ \t]*{re.escape(END)}\r?\n"
    focus_block = (BEGIN + "\n" + bloc + END + "\n").replace("\n", nl)
    updated, replacements = re.subn(pattern, lambda _: focus_block, original, count=1)
    if not replacements:
        end = original.rindex("}")
        updated = original[:end].rstrip() + 2 * nl + focus_block + nl + original[end:]
    generic.write_text(updated, encoding="utf-8", newline="")

    write(mod, f"common/scripted_triggers/{PREFIX}.txt", f"""ktits_irakut_partner_live = {{
    {partner_live}
}}
ktits_irakut_alliance_applicant = {{
    {applicant_ok}
}}
# Scope = prospective leader; ROOT = applicant.
ktits_irakut_alliance_candidate = {{
    is_faction_leader = yes
    ktits_ally_tension_ok = yes
    NOR = {{
        ktits_ally_barred = yes
        has_war_with = ROOT
        any_allied_country = {{ has_war_with = ROOT }}
    }}
    OR = {{
        tag = var:ROOT.{PARTNER}
        is_in_faction_with = var:ROOT.{PARTNER}
    }}
    OR = {{
        has_government = casuality
        ROOT = {{ NOT = {{ has_government = casuality }} }}
    }}
    OR = {{
{ideology_match}
        any_country = {{ has_war_with = ROOT has_war_with = PREV }}
    }}
}}
# Scope = potential partner; FROM = applicant in the event.
ktits_irakut_cooperation_valid = {{
    NOT = {{ has_war_with = FROM }}
    FROM = {{
        {READY}
        NOT = {{ ktits_irakut_partner_live = yes }}
    }}
}}
""")
    write(mod, f"common/opinion_modifiers/{PREFIX}.txt",
          f"opinion_modifiers = {{ {PREFIX}_treaty = {{ value = 25 }} }}\n")
    write(mod, f"common/decisions/categories/{PREFIX}.txt", f"""{PREFIX}_category = {{
    icon = generic_propaganda
    visible = {{ has_completed_focus = {treaty} }}
}}
""")
    write(mod, f"common/decisions/{PREFIX}.txt", f"""{PREFIX}_category = {{
    {PREFIX}_offer = {{
        icon = generic_propaganda
        target_root_trigger = {{
            has_completed_focus = {treaty}
            {READY}
            NOT = {{ ktits_irakut_partner_live = yes }}
        }}
        target_trigger = {{
            FROM = {{
                NOR = {{ tag = ROOT has_war_with = ROOT ktits_powder_irakut_member = yes }}
                OR = {{
                    is_major = yes
                    num_of_factories > {FOUND_FACTORIES - 1}
                    tag = {soviet}
                    tag = {tyamov}
                }}
            }}
            OR = {{
                AND = {{ {patron("soviet", soviet)} FROM = {{ tag = {soviet} }} }}
                AND = {{ {patron("tyamov", tyamov)} FROM = {{ tag = {tyamov} }} }}
                NOR = {{ AND = {{ {patron("soviet", soviet)} }} AND = {{ {patron("tyamov", tyamov)} }} }}
            }}
        }}
        available = {{
            NOR = {{ has_country_flag = {PREFIX}_offer_pending has_country_flag = {PREFIX}_offer_declined }}
        }}
        fire_only_once = no
        complete_effect = {{
            set_country_flag = {{ flag = {PREFIX}_offer_pending days = 30 }}
            FROM = {{ country_event = {{ id = {PREFIX}.1 }} }}
        }}
        ai_will_do = {{ base = 5 }}
    }}

    {PREFIX}_request = {{
        icon = generic_propaganda
        target_root_trigger = {{
            has_country_flag = {OPEN}
            ktits_irakut_alliance_applicant = yes
        }}
        target_trigger = {{ FROM = {{ ktits_irakut_alliance_candidate = yes }} }}
        available = {{
            NOR = {{
                has_country_flag = ktits_ally_refused
                has_country_flag = {PREFIX}_join_pending
                has_country_flag = {PREFIX}_join_cooldown
            }}
        }}
        cost = 50
        fire_only_once = no
        complete_effect = {{
            set_country_flag = {{ flag = {PREFIX}_join_pending days = 30 }}
            set_country_flag = {{ flag = {PREFIX}_join_cooldown days = 90 }}
            FROM = {{ country_event = {{ id = {PREFIX}.2 }} }}
        }}
        ai_will_do = {{
            base = 0
            modifier = {{ add = 6 has_opinion = {{ target = FROM value > -1 }} }}
        }}
    }}
}}
""")
    write(mod, f"events/{PREFIX}.txt", f"""add_namespace = {PREFIX}

country_event = {{
    id = {PREFIX}.1
    title = {PREFIX}.1.t
    desc = {PREFIX}.1.d
    picture = {PICTURE}
    is_triggered_only = yes
    timeout_days = 30

    option = {{
        name = {PREFIX}.1.a
        trigger = {{ ktits_irakut_cooperation_valid = yes }}
        ai_chance = {{ base = 100 modifier = {{ factor = 0 has_opinion = {{ target = FROM value < 0 }} }} }}
        FROM = {{
            set_variable = {{ {PARTNER} = ROOT }}
            add_opinion_modifier = {{ target = ROOT modifier = {PREFIX}_treaty }}
            clr_country_flag = {PREFIX}_offer_pending
            country_event = {{ id = {PREFIX}.3 }}
        }}
        add_opinion_modifier = {{ target = FROM modifier = {PREFIX}_treaty }}
    }}
    option = {{
        name = {PREFIX}.1.b
        ai_chance = {{
            base = 0
            modifier = {{ add = 100 OR = {{
                NOT = {{ ktits_irakut_cooperation_valid = yes }}
                has_opinion = {{ target = FROM value < 0 }}
            }} }}
        }}
        FROM = {{
            clr_country_flag = {PREFIX}_offer_pending
            set_country_flag = {{ flag = {PREFIX}_offer_declined days = 180 }}
            country_event = {{ id = {PREFIX}.4 }}
        }}
    }}
}}

country_event = {{
    id = {PREFIX}.2
    title = {PREFIX}.2.t
    desc = {PREFIX}.2.d
    picture = {PICTURE}
    is_triggered_only = yes
    timeout_days = 30

    option = {{
        name = {PREFIX}.2.a
        trigger = {{
            {leader_can_admit}
            FROM = {{
                ktits_irakut_alliance_applicant = yes
                has_country_flag = {OPEN}
                NOT = {{ has_country_flag = ktits_ally_refused }}
            }}
            {holder_in_faction}
            ktits_ally_invite_match = yes
        }}
        ai_chance = {{ base = 100 modifier = {{ factor = 0 has_opinion = {{ target = FROM value < 0 }} }} }}
        add_to_faction = FROM
        FROM = {{ clr_country_flag = {PREFIX}_join_pending }}
    }}
    option = {{
        name = {PREFIX}.2.b
        ai_chance = {{ base = 1 modifier = {{ add = 1000 has_opinion = {{ target = FROM value < 0 }} }} }}
        FROM = {{
            clr_country_flag = {PREFIX}_join_pending
            set_country_flag = {{ flag = ktits_ally_refused value = 1 days = 180 }}
            country_event = {{ id = {PREFIX}.5 }}
        }}
    }}
}}
""" + "".join(f"""
country_event = {{
    id = {PREFIX}.{number}
    title = {PREFIX}.{number}.t
    desc = {PREFIX}.{number}.d
    picture = {PICTURE}
    is_triggered_only = yes
    option = {{ name = {PREFIX}_acknowledge }}
}}
""" for number in (3, 4, 5)))
    localize(mod, exit_root, exit_final, unite, treaty, join)


def localize(mod, exit_root, exit_final, unite, treaty, join):
    loc = {
        exit_root: ("Прекратить наступательную подготовку", "Halt Offensive Preparations"),
        exit_root + "_desc": ("Правительство отзывает приказы и открывает переговоры.", "The government recalls its orders and opens talks."),
        exit_final: ("Договоры о ненападении", "Non-Aggression Pacts"),
        exit_final + "_desc": ("Соседи обмениваются гарантиями безопасности.", "Neighbours exchange security guarantees."),
        unite: ("Объявить объединение региона", "Declare Regional Unification"),
        unite + "_desc": ("Представители собранных территорий объявляют об общем управлении.", "Representatives of the united territories announce a common administration."),
        treaty: ("Договор о сотрудничестве", "Cooperation Treaty"),
        treaty + "_desc": ("Дипломаты обсуждают поставки и подготовку специалистов.", "Diplomats discuss shipments and training for specialists."),
        join: ("Просить о вступлении в альянс", "Seek Alliance Membership"),
        join + "_desc": ("Правительство передаёт лидеру альянса официальный запрос.", "The government submits a formal request to the alliance leader."),
    }
    texts = {
        "pact_tt": ("Заключён договор о ненападении с соседом из того же региона.", "A non-aggression pact is in force with a neighbour in the same region."),
        "majority_tt": ("Механика Иракута завершена. Собрано стран региона: [?ktits_powder_irakut_count|0] из 3. Требуется 2.", "The Irakut mechanic has ended. Regional countries united: [?ktits_powder_irakut_count|0] of 3. Requires 2."),
        "negotiate_tt": ("Отменяет наступательные планы и блокирует их подготовку. Договор можно предложить соседу через дипломатию.", "Cancels offensive plans and prevents new ones. A pact can be proposed to a neighbour through diplomacy."),
        "invite_tt": ("Открывает предложение о сотрудничестве. Выбранный покровитель получает первое приглашение.", "Unlocks cooperation offers. The chosen patron receives the first invitation."),
        "join_tt": ("Открывает решение о вступлении в альянс партнёра.", "Unlocks a decision to request membership in the partner's alliance."),
        "category": ("Дипломатия объединённого Иракута", "Diplomacy of a United Irakut"),
        "category_desc": ("Представители Иракута везут в чужие столицы бумаги с новой общей печатью.", "Irakut's envoys carry papers bearing their new common seal to foreign capitals."),
        "offer": ("Предложить сотрудничество: [FROM.GetName]", "Offer Cooperation: [FROM.GetName]"),
        "offer_desc": ("Делегация готова обсудить обмен специалистами и поставки.", "The delegation is ready to discuss exchanges of specialists and supplies."),
        "request": ("Просить о вступлении: [FROM.GetName]", "Request Membership: [FROM.GetName]"),
        "request_desc": ("Посланники представят просьбу о вступлении лидеру альянса.", "Envoys will present the membership request to the alliance leader."),
        "acknowledge": ("Принять к сведению", "Take Note"),
        ".1.t": ("Предложение о сотрудничестве", "An Offer of Cooperation"),
        ".1.d": ("Делегация из [FROM.GetName] предлагает договориться о поставках и обмене специалистами.", "A delegation from [FROM.GetName] proposes an agreement on supplies and the exchange of specialists."),
        ".1.a": ("Заключить договор", "Sign the Treaty"),
        ".1.b": ("Отклонить предложение", "Decline the Offer"),
        ".2.t": ("Запрос на вступление в альянс", "An Application for Alliance Membership"),
        ".2.d": ("Посланники из [FROM.GetName] передали прошение о вступлении в наш альянс.", "Envoys from [FROM.GetName] have delivered a request to join our alliance."),
        ".2.a": ("Принять в альянс", "Admit to the Alliance"),
        ".2.b": ("Отклонить просьбу", "Decline the Request"),
        ".3.t": ("Договор подписан", "Treaty Signed"),
        ".3.d": ("Представители [FROM.GetName] согласились на сотрудничество. Делегации обменялись подписанными экземплярами.", "Representatives of [FROM.GetName] have agreed to cooperate. The delegations exchanged signed copies."),
        ".4.t": ("Предложение отклонено", "Offer Declined"),
        ".4.d": ("Делегация вернулась из [FROM.GetName] без подписи под договором.", "The delegation returned from [FROM.GetName] without a signature on the treaty."),
        ".5.t": ("Просьба о вступлении отклонена", "Membership Request Declined"),
        ".5.d": ("Посланникам из [ROOT.GetName] передали отказ. Действующий договор о сотрудничестве остаётся в силе.", "The envoys from [ROOT.GetName] received a refusal. The existing cooperation treaty remains in force."),
    }
    loc.update({PREFIX + (key if key.startswith(".") else "_" + key): value for key, value in texts.items()})
    for column, lang in enumerate(("russian", "english")):
        L.write_yml(mod / f"localisation/{lang}/{PREFIX}_l_{lang}.yml", lang,
                    [(key, names[column]) for key, names in loc.items()])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mod", type=Path, default=Path(L.DEFAULT_MOD))
    build(parser.parse_args().mod)
