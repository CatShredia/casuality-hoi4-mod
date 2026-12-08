"""Generate Baku Powder Keg decisions and regional unification rules."""

import argparse
from pathlib import Path
from textwrap import indent

import lore_data as L
from kytai_irakut_data import ENCLAVES


REGIONS = {
    "baku": (3, ("Z01", "Z02", "Z03", "Z04", "Z06")),
    "irakut": (2, ("IRR", "IRK", "MUS")),
}
ATTACK_TEXT = {
    "Z01": (
        "Штаб изучает дороги из Айдалии и Тямовского рейха. На границе Дальмирии важно знать, где сходятся обозы.",
        "The staff studies the roads from Aidalia and the Tyam Reich to see where supply wagons converge on Dalmiria's border.",
        "Офицеры разложили по конвертам схемы дорог к Вельград-Маре. Курьеры ждут распоряжений.",
        "Officers have sealed the road maps to Velgrad-Mare in envelopes. Couriers await their orders.",
    ),
    "Z02": (
        "Штаб сверяет сухопутные маршруты с лоциями Среднего моря. У рашидийского берега нельзя рассчитывать на одну дорогу.",
        "The staff checks the land routes against charts of the Middle Sea. No single road will do along the Rashidian coast.",
        "На картах Рашидии отмечены участки, где колонны легко заметить с моря.",
        "The maps of Rashidia now show where columns can be spotted from the sea.",
    ),
    "Z03": (
        "Часовые смотрят на пролив, а штаб ищет обходные дороги по трансильдавскому берегу.",
        "Sentries watch the strait while staff officers look for ways around the Transildavian shore.",
        "Готовый план учитывает движение у пролива между Кряхтским и Средним морями.",
        "The finished plan accounts for traffic at the strait between the Kryakht and Middle seas.",
    ),
    "Z04": (
        "Картографы помечают, где дорога в Македорею сближается с берегом Среднего моря.",
        "The cartographers mark where the road into Macedorea comes close to the Middle Sea.",
        "Для македорейского направления подготовлены отдельные маршруты к проливу и вдоль берега.",
        "Separate routes are ready for the Macedorean front, one towards the strait and another along the shore.",
    ),
    "Z06": (
        "Штаб разыскивает карты бывшей восточной Иберадии, чтобы сверить дороги к Сарагоса-Кала.",
        "The staff digs out maps of former eastern Iberadia to check the roads to Saragosa-Kala.",
        "Дороги в глубь Арагонии сверены. В приказах отдельно отмечены пути снабжения от границы.",
        "The roads into Aragonia have been checked, and the orders identify the supply routes from the border.",
    ),
    "IRR": (
        "Для подходов к Дехлагарху штаб собирает сведения о бродах и переправах через Ирракию.",
        "To plan the approaches to Dehlagarh, the staff gathers reports on fords and crossings across Irrakia.",
        "На схеме ирракийского направления у каждой переправы через Инди и Гангару есть запасной маршрут.",
        "On the Irrakian road map, every crossing of the Indi and Gangara has an alternative.",
    ),
    "IRK": (
        "По долине Инди пути к Лахарабаду кажутся прямыми только на мелкомасштабной карте.",
        "The roads up the Indi valley to Laharabad look straight only on a small-scale map.",
        "Штаб свёл примечания о притоках Инди и дорогах у Хиндугарского хребта в один план.",
        "The staff has brought its notes on the Indi tributaries and the roads by the Hindugar Range into one plan.",
    ),
    "MUS": (
        "На пути к Мандалаяту штаб изучает лоции Иравары и ищет места для переправ.",
        "On the approaches to Mandalayat, the staff studies the Iravara charts and looks for crossing sites.",
        "Маршруты к Мандалаяту готовы. В приложении к приказам перечислены дороги к южному берегу Муси.",
        "The routes to Mandalayat are ready. An annex to the orders lists roads to Musi's southern shore.",
    ),
}
P = "ktits_powder_"
SPIRIT = "ktits_baku_powder_keg"
GOAL = P + "regional_goal"
CATEGORY = P + "category"
ATTACK_BUSY = P + "offense_preparing"
ATTACK_READY = P + "offense_ready"
DEFENSE = P + "prepare_defense"
DEFENSE_READY = P + "defense_ready"
FORTIFIED = P + "fortified"
ICON = "GFX_decision_generic_prepare_civil_war"
ATTACK_COST = 50
ATTACK_DAYS = 60
PLAN_DAYS = 90
AI_START = "1936.3.1"
AI_WAR_COOLDOWN = 180
AI_REASSESS_DAYS = 30
AI_BUSY = P + "baku_ai_campaign"
AI_REASSESS = P + "baku_ai_reassess"
AI_COOLDOWN = P + "baku_ai_cooldown"


def block(key, *lines):
    return f"{key} = {{\n" + indent("\n".join(lines), "\t") + "\n}"


def no(condition):
    return f"NOT = {{ {condition} }}"


def guarded(conditions, *effects):
    return block("if", block("limit", *conditions), *effects)


def state_groups(info):
    """Partition by original map owner, restoring the origin of colonial enclaves."""
    tags = {lore: tag for tag, lore in info["tag2lore"].items()}
    participants = {tags[member]: [] for _, members in REGIONS.values() for member in members}
    for sid, state in sorted(info["states"].items()):
        origin = ENCLAVES.get(sid, (state["owner"],))[0]
        if origin in participants:
            participants[origin].append(sid)
    if any(not states for states in participants.values()):
        raise ValueError(f"Missing original territory: {[tag for tag in participants if not participants[tag]]}")
    missing = ENCLAVES.keys() - info["states"].keys()
    if missing:
        raise ValueError(f"Missing original enclave states: {sorted(missing)}")
    return {
        region: {tags[lore]: participants[tags[lore]] for lore in members}
        for region, (_, members) in REGIONS.items()
    }, tags


def mission(key, days, flag, *timeout):
    return block(
        key, f"icon = {ICON}",
        "activation = { always = no }", f"visible = {{ has_country_flag = {flag} }}",
        "available = { always = no }", f"days_mission_timeout = {days}",
        "is_good = no", block("timeout_effect", *timeout),
    )


def historical_target(tag, eligible):
    """Return the campaign rules and cleanup for an original Baku target."""
    plan = f"{P}baku_ai_plan_{tag.lower()}"
    valid = f"{plan}_valid"
    cancel = (
        f"clr_country_flag = {plan}",
        f"clr_country_flag = {AI_BUSY}",
        f"set_country_flag = {{ flag = {AI_REASSESS} days = {AI_REASSESS_DAYS} }}",
    )
    trigger = block(
        valid, "is_ai = yes", "is_subject = no", "has_war = no",
        eligible, no(f"is_in_faction_with = {tag}"),
        f"{tag} = {{ is_ai = yes is_subject = no has_war = no }}",
        block("strength_ratio", f"tag = {tag}", "ratio > 0.9"),
    )
    tick = guarded(
        (f"has_country_flag = {plan}",),
        guarded((no(f"{valid} = yes"),), *cancel),
        block("else_if",
              block("limit", f"has_country_flag = {{ flag = {plan} days > {ATTACK_DAYS + PLAN_DAYS - 1} }}"),
              *cancel,
              block("declare_war_on", f"target = {tag}", f"type = {GOAL}"),
              f"set_global_flag = {{ flag = {AI_COOLDOWN} days = {AI_WAR_COOLDOWN} }}"),
    )
    start = guarded(
        (no(f"has_country_flag = {AI_BUSY}"), f"{valid} = yes"),
        f"add_political_power = -{ATTACK_COST}", f"set_country_flag = {plan}", f"set_country_flag = {AI_BUSY}",
    )
    cleanup = guarded((f"has_country_flag = {plan}",), *cancel)
    threat = block("AND", f"tag = {tag}", block(
        "any_other_country", f"has_country_flag = {{ flag = {plan} days > {ATTACK_DAYS - 1} }}"))
    return trigger, tick, start, cleanup, threat


def generate(info):
    groups, tags = state_groups(info)
    triggers, effects, decisions, daily = [], [], [], []
    goal_targets, goal_states = [], []
    offense_cleanup, track_targets, members_active = [], [], []
    historical_start, historical_tick, historical_threats = [], [], []
    locale = []

    def loc(key, ru, en):
        locale.append((key, ru, en))

    def notify(number):
        return guarded(("is_ai = no",), f"country_event = {{ id = {P}events.{number} }}")

    for region, members in groups.items():
        name = f"{P}{region}"
        active = f"{name}_active = yes"
        closed = f"has_global_flag = {name}_closed"
        count = f"{name}_count"
        membership = f"{name}_member = yes"
        region_state = f"{name}_state = yes"
        members_active.append(active)
        loc(f"{name}_majority_tt",
            f"Собрано исходных территорий стран региона: [?{count}|0] из {len(members)}.",
            f"Original territories reunited: [?{count}|0] of {len(members)} countries.")
        triggers.extend((
            block(f"{name}_member", block("OR", *(f"original_tag = {tag}" for tag in members))),
            block(f"{name}_active", membership, no(closed)),
            block(f"{name}_state", block("OR", *(
                f"state = {sid}" for states in members.values() for sid in states
            ))),
        ))
        full_sets = []
        for tag, states in members.items():
            full = f"{name}_holds_{tag.lower()}"
            triggers.append(block(full, *(
                test for sid in states for test in (f"owns_state = {sid}", f"controls_state = {sid}")
            )))
            full_sets.append(f"{full} = yes")
        triggers.append(block(
            f"{name}_majority", "is_subject = no",
            block("count_triggers", f"amount = {REGIONS[region][0]}", *full_sets),
        ))
        effects.append(block(
            f"{name}_count_territories",
            f"set_variable = {{ var = {count} value = 0 }}",
            *(guarded((test,), f"add_to_variable = {{ var = {count} value = 1 }}") for test in full_sets),
        ))
        daily.extend((
            f"{name}_count_territories = yes",
            guarded((no(closed), f"{name}_majority = yes"),
                    f"set_global_flag = {name}_closed",
                    block("every_country", block("limit", membership), f"{P}clear = yes")),
        ))
        if region == "irakut":
            seen = f"has_country_flag = {name}_majority_seen"
            daily.append(guarded((no(seen), f"{name}_majority = yes"),
                                 f"set_country_flag = {name}_majority_seen",
                                 "mark_focus_tree_layout_dirty = yes"))
            daily.append(block("else_if", block("limit", seen, no(f"{name}_majority = yes")),
                               f"clr_country_flag = {name}_majority_seen",
                               "mark_focus_tree_layout_dirty = yes"))
        goal_states.append(block("AND", f"ROOT = {{ {membership} }}", region_state))

        for lore in REGIONS[region][1]:
            tag = tags[lore]
            target = tag.lower()
            prepare, display = f"{P}prepare_{target}", f"{P}ready_{target}"
            eligible = f"{P}can_target_{target} = yes"
            planning, ready, registered, invalid = (
                f"{P}{flag}_{target}" for flag in ("planning", "prepared", "registered", "invalidated")
            )
            triggers.append(block(
                f"{P}can_target_{target}", active, f"has_idea = {SPIRIT}",
                f"country_exists = {tag}",
                no(f"original_tag = {tag}"), f"is_neighbor_of = {tag}",
                no(f"has_war_with = {tag}"), no(f"has_truce_with = {tag}"),
                no(f"has_non_aggression_pact_with = {tag}"),
                f"{tag} = {{ any_owned_state = {{ {region_state} is_controlled_by = PREV }} }}",
            ))
            attack_ai = ["has_offensive_war = no"]
            cleanup = ()
            if region == "baku":
                trigger, tick, start, cleanup, threat = historical_target(tag, eligible)
                triggers.append(trigger)
                historical_tick.append(tick)
                historical_start.append(start)
                historical_threats.append(threat)
                attack_ai.append(no("is_historical_focus_on = yes"))
                cleanup = (cleanup,)
            goal_targets.append(block("AND", f"PREV = {{ tag = {tag} }}",
                                      f"ROOT = {{ {eligible} has_country_flag = {ready} }}"))
            clear_target = f"{P}cancel_{target}"
            purge = f"{P}purge_goal_{target}"
            has_goal = f"has_wargoal_against = {{ target = {tag} type = {GOAL} }}"
            justifying = f"is_justifying_wargoal_against = {tag}"
            remove_goal = block("remove_wargoal", f"type = {GOAL}", f"target = {tag}")
            effects.append(block(
                purge,
                guarded((f"country_exists = {tag}", block("OR", justifying, has_goal)), remove_goal),
                guarded((block("OR", no(f"country_exists = {tag}"),
                               block("AND", no(justifying), no(has_goal))),),
                        f"clr_country_flag = {registered}", f"clr_country_flag = {invalid}"),
            ))
            effects.append(block(
                clear_target,
                *cleanup,
                guarded((f"has_country_flag = {planning}",),
                        f"clr_country_flag = {planning}", f"clr_country_flag = {ATTACK_BUSY}",
                        f"remove_decision = {prepare}", notify(3)),
                guarded((f"has_country_flag = {ready}",),
                        f"clr_country_flag = {ready}", f"clr_country_flag = {ATTACK_READY}",
                        f"remove_mission = {display}"),
                guarded((f"has_country_flag = {registered}",),
                        f"set_country_flag = {invalid}", f"{purge} = yes"),
            ))
            offense_cleanup.append(f"{clear_target} = yes")
            track_targets.extend((
                guarded((block("OR", f"has_country_flag = {planning}", f"has_country_flag = {registered}"),
                         no(eligible)), f"{clear_target} = yes"),
                block("else_if", block("limit", f"has_country_flag = {invalid}"), f"{purge} = yes"),
                block("else_if", block("limit", f"has_country_flag = {registered}",
                                       no(f"has_country_flag = {ready}"), no(justifying), no(has_goal)),
                      f"clr_country_flag = {registered}"),
            ))
            decisions.extend((
                block(
                    prepare, f"icon = {ICON}", f"cost = {ATTACK_COST}", f"days_remove = {ATTACK_DAYS}",
                    block("visible", eligible),
                    block("available", no(f"has_country_flag = {ATTACK_BUSY}"),
                          no(f"has_country_flag = {ATTACK_READY}"),
                          no(f"has_country_flag = {AI_BUSY}"),
                          no(f"has_country_flag = {invalid}")),
                    block("ai_will_do", "base = 0",
                          block("modifier", "add = 10", *attack_ai,
                                block("strength_ratio", f"tag = {tag}", "ratio > 1"))),
                    block("complete_effect", block("hidden_effect",
                                                    f"set_country_flag = {ATTACK_BUSY}",
                                                    f"set_country_flag = {planning}")),
                    block("remove_effect", block(
                        "hidden_effect",
                        guarded((f"has_country_flag = {planning}",),
                                f"clr_country_flag = {ATTACK_BUSY}", f"clr_country_flag = {planning}",
                                guarded((eligible,), f"set_country_flag = {ATTACK_READY}",
                                        f"set_country_flag = {ready}", f"set_country_flag = {registered}",
                                        f"clr_country_flag = {invalid}",
                                        f"activate_mission = {display}", notify(1)),
                                block("else", notify(3))),
                    )),
                ),
                mission(display, PLAN_DAYS, ready, block("hidden_effect", f"clr_country_flag = {ready}",
                                                  f"clr_country_flag = {ATTACK_READY}")),
            ))
            country = "$" + tag + "$"
            loc(prepare, f"Составить план наступления против {country}", f"Plan an offensive against {country}")
            plan_ru, plan_en, ready_ru, ready_en = ATTACK_TEXT[lore]
            loc(prepare + "_desc", plan_ru, plan_en)
            loc(display, f"План наступления против {country} готов", f"Offensive plan against {country} ready")
            loc(display + "_desc", ready_ru, ready_en)

    historical_war = f"{P}baku_regional_war"
    historical_threat = f"{P}baku_ai_threat"
    triggers.extend((
        block(f"{P}active", f"has_idea = {SPIRIT}", block("OR", *members_active)),
        block(historical_war, f"{P}baku_member = yes",
              block("any_enemy_country", f"{P}baku_member = yes")),
        block(historical_threat, block("OR", *historical_threats)),
    ))
    daily.extend((
        guarded((f"{historical_war} = yes",),
                f"set_global_flag = {{ flag = {AI_COOLDOWN} days = {AI_WAR_COOLDOWN} }}"),
        guarded((f"has_country_flag = {AI_BUSY}",), *historical_tick),
        block("else_if", block("limit",
              f"{P}baku_active = yes", f"has_idea = {SPIRIT}", "is_ai = yes",
              "is_subject = no", "has_war = no",
              block("OR", block("AND", "is_historical_focus_on = yes", f"date > {AI_START}"),
                    block("AND", "is_historical_focus_on = no", "date > 1937.5.1")),
              no(f"has_political_power < {ATTACK_COST}"),
              no(f"has_country_flag = {ATTACK_BUSY}"), no(f"has_country_flag = {ATTACK_READY}"),
              no(f"has_country_flag = {AI_REASSESS}"), no(f"has_global_flag = {AI_COOLDOWN}"),
              no(block("any_country", block("OR", f"has_country_flag = {AI_BUSY}", f"{historical_war} = yes")))),
              *historical_start),
    ))
    effects.extend((
        block(f"{P}cancel_offense", *offense_cleanup),
        block(f"{P}clear", f"remove_ideas = {SPIRIT}", f"{P}cancel_offense = yes",
              guarded((f"has_country_flag = {DEFENSE}",),
                      f"clr_country_flag = {DEFENSE}", f"remove_decision = {DEFENSE}"),
              guarded((f"has_country_flag = {DEFENSE_READY}",),
                      f"clr_country_flag = {DEFENSE_READY}", f"remove_mission = {DEFENSE_READY}"),
              f"remove_ideas = {FORTIFIED}",
              "ktits_ally_allow_found = yes"),
        block(f"{P}leave", f"set_country_flag = {P}left", f"{P}clear = yes"),
        block(f"{P}irakut_revolution_won", guarded((
            block("OR", f'original_tag = {tags["IRR"]}', f'original_tag = {tags["IRK"]}'),
            no(f"has_global_flag = {P}irakut_closed"), no(f"has_country_flag = {P}left"),
        ), f"add_ideas = {SPIRIT}", "ktits_ally_purge_barred = yes", "ktits_ally_allow_found = yes")),
    ))
    decisions.extend((
        block(
            DEFENSE, f"icon = {ICON}", "cost = 35", "days_remove = 45",
            block("visible", f"{P}active = yes"),
            block("available", no(f"has_country_flag = {DEFENSE}"), no(f"has_idea = {FORTIFIED}")),
            block("ai_will_do", "base = 5", block("modifier", "add = 25",
                  block("OR", "has_defensive_war = yes", f"{historical_threat} = yes", block(
                      "any_neighbor_country", block("OR", "has_wargoal_against = PREV",
                                                     "is_justifying_wargoal_against = PREV"))))),
            block("complete_effect", block("hidden_effect", f"set_country_flag = {DEFENSE}")),
            block("remove_effect", block(
                "hidden_effect",
                guarded((f"has_country_flag = {DEFENSE}",),
                        f"clr_country_flag = {DEFENSE}",
                        guarded((f"{P}active = yes",), f"set_country_flag = {DEFENSE_READY}",
                                f"activate_mission = {DEFENSE_READY}",
                                block("add_timed_idea", f"idea = {FORTIFIED}", "days = 180"), notify(2))))),
        ),
        mission(DEFENSE_READY, 180, DEFENSE_READY, f"clr_country_flag = {DEFENSE_READY}"),
    ))
    loc(CATEGORY, "Бакинская пороховая бочка", "Baku Powder Keg")
    loc(CATEGORY + "_desc", "Штаб держит под рукой карты пограничных дорог, пока дипломаты ищут выход.",
        "The staff keeps the border maps close while diplomats look for a way out.")
    loc(DEFENSE, "Укрепить подступы", "Fortify the approaches")
    loc(DEFENSE + "_desc", "Инженеры выбирают рубежи, где дивизии смогут встретить вторжение.",
        "Engineers pick positions where the divisions can meet an invasion.")
    loc(DEFENSE_READY, "Подступы укреплены", "Approaches fortified")
    loc(DEFENSE_READY + "_desc", "Полевые укрепления и разведанные рубежи помогают обороне на национальных территориях.",
        "Fieldworks and surveyed positions help divisions defend core territory.")
    loc(FORTIFIED, "Укреплённые подступы", "Fortified approaches")
    loc(FORTIFIED + "_desc", "Подступы к городам уже разведаны, и гарнизоны знают, где встретить наступление.",
        "The roads into the towns have been surveyed, and garrisons know where to meet an advance.")
    loc(GOAL, "Захват штата по плану наступления", "Take state under the offensive plan")
    loc(GOAL + "_desc", "Захватить $STATE|Y$ у государства $TARGET|Y$.", "Take $STATE|Y$ from $TARGET|Y$.")
    loc(GOAL + "_short_desc", "План сокращает срок обоснования цели войны в регионе.",
        "The plan shortens justification for a war goal in the region.")
    events = []
    for number, (ru_title, en_title, ru_desc, en_desc) in enumerate((
        ("План наступления готов", "The offensive plan is ready",
         "Картографы сложили последние карты. Генштаб может обосновать наступление на выбранном направлении.",
         "The cartographers have folded the last maps. The general staff can now justify an offensive on the chosen front."),
        ("Подступы укреплены", "The approaches are fortified",
         "Инженеры закончили работы. Войска получили карты укрытий и путей отхода.",
         "The engineers have finished. The troops have maps of the shelters and fallback routes."),
        ("План наступления отменён", "The offensive plan was cancelled",
         "В штабе сняли карты со стен. Приготовления на выбранном направлении прекращены.",
         "The staff has taken down the maps. Preparations on the chosen front have stopped."),
    ), 1):
        event = f"{P}events.{number}"
        loc(event + ".t", ru_title, en_title)
        loc(event + ".d", ru_desc, en_desc)
        loc(event + ".a", "Принято.", "Understood.")
        events.append(block("country_event", f"id = {event}", f"title = {event}.t",
                            f"desc = {event}.d", "is_triggered_only = yes",
                            f"option = {{ name = {event}.a }}"))
    return {
        "common/scripted_triggers/ktits_powder.txt": "\n\n".join(triggers),
        "common/scripted_effects/ktits_powder.txt": "\n\n".join(effects),
        "common/on_actions/ktits_powder.txt": block(
            "on_actions", block("on_daily", block("effect", *daily, *track_targets))),
        "common/decisions/categories/ktits_powder.txt": block(
            CATEGORY, f"icon = {ICON}", f"visible = {{ {P}active = yes }}"),
        "common/decisions/ktits_powder.txt": block(CATEGORY, *decisions),
        "common/ideas/ktits_powder.txt": block(
            "ideas", block("country", block(
                FORTIFIED, "picture = generic_guerilla_warfare",
                "allowed = { always = no }", "removal_cost = -1",
                "modifier = { army_core_defence_factor = 0.10 }"))),
        "common/wargoals/ktits_powder.txt": block(
            "wargoal_types", block(
                GOAL, "# Same time formula as take_state, with both cost terms multiplied by 0.75.",
                block("allowed", block("OR", *goal_targets)),
                block("take_states", "is_owned_by = PREV", "is_controlled_by = PREV",
                      block("OR", *goal_states)),
                "generate_base_cost = 150", "generate_per_state_cost = 37.5",
                "take_states_limit = 5", "take_states_cost = -20", "expire = 60", "threat = 2")),
        "events/ktits_powder_events.txt": f"add_namespace = {P}events\n\n" + "\n\n".join(events),
    }, locale


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mod", type=Path, default=L.DEFAULT_MOD)
    mod = parser.parse_args().mod
    files, locale = generate(L.load_mod(mod))
    for rel, text in files.items():
        path = mod / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text + "\n", encoding="utf-8", newline="\n")
    for column, lang in ((1, "russian"), (2, "english")):
        L.write_yml(str(mod / f"localisation/{lang}/ktits_powder_l_{lang}.yml"),
                    lang, [(row[0], row[column]) for row in locale])
    print(f"Baku Powder Keg: {len(files)} script files, {len(locale)} localisation keys")


if __name__ == "__main__":
    main()
