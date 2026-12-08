"""Append the MLN and AME paths to generic and generate their rules and events."""

import argparse
import re
from pathlib import Path

import lore_data as L


BRITTAN = "TEZ"
SOVIET = "MAK"
ACTIVE = "ktits_irakut_revolution_active"
TOOK_ENCLAVE = "ktits_irakut_revolution_took_enclave"
PATRON = "ktits_irakut_patron_"
MARKER = "KTITS IRAKUT PATHS"
NAMESPACE = "ktits_irakut_paths"

COUNTRIES = {
    "MLN": {
        "name": ("Ирракия", "Irrakia"), "enclave": 480, "event_base": 10,
        "intro": (
            "Два берега Инди",
            "Инди проходит через земли двух государств. В Дехлагархе собирают налоги и чинят дороги, но над одним из ирракийских штатов по-прежнему развевается флаг Бриттана. Пока столица решает, сколько свободы ей нужно, люди по обоим берегам уже знают, сколько стоит новая дорога.",
            "Both Banks of the Indi",
            "The Indi runs through two countries. Dehlagarh collects taxes and repairs its roads, but Brittan's flag still flies over one of Irrakia's states. While the capital debates how much freedom it wants, people on both banks already know the price of a new road.",
        ),
        "mission": ("Торговля по Инди", "Грузы идут по старым руслам, только теперь купцы везут станки.",
                    "Trade Along the Indi", "Cargo follows the old waterways. This time the merchants are carrying machine tools."),
        "industry": ("Школы при мастерских", "Подмастерья учатся читать чертежи рядом со станками.",
                     "Workshop Schools", "Apprentices learn to read blueprints beside the machines."),
        "council": ("Дехлагархский совет", "Столица собирает подписи под проектом собственного управления.",
                    "The Dehlagarh Council", "The capital gathers signatures for a proposal to govern its own affairs."),
        "roads": ("Дороги между рынками", "Купцы договариваются о ремонте дорог, ведущих к речным переправам.",
                  "Roads Between Markets", "Merchants agree to repair the roads leading to the river crossings."),
        "defense": ("Береговая оборона", "На побережье учатся снабжать посты и менять расчёты.",
                    "Coastal Defense", "Coastal crews learn to supply their posts and rotate their watches."),
    },
    "AME": {
        "name": ("Иракиккистан", "Irakikkistan"), "enclave": 679, "event_base": 30,
        "intro": (
            "От хребта до Инди",
            "В Лахарабаде знают, где начинается Инди и куда она течёт. Труднее ответить, где заканчивается власть местного правительства. У северных перевалов ждут новых дорог, а в столице спорят, сколько решений ещё придётся согласовывать с Джоном.",
            "From the Range to the Indi",
            "Laharabad knows where the Indi rises and where it flows. The limits of the local government's authority are harder to place. The northern passes are waiting for new roads while the capital debates how many decisions still need John's approval.",
        ),
        "mission": ("Миссия в Лахарабаде", "Инструкторы и местные офицеры сверяют полевые уставы.",
                    "Mission to Laharabad", "Instructors and local officers compare their field manuals."),
        "industry": ("Мастерские на Сатлае", "На берегу Сатлая открываются мастерские ремонта снаряжения.",
                     "Workshops on the Satlai", "Equipment repair shops open on the banks of the Satlai."),
        "council": ("Совет Лахарабада", "Представители округов собираются ради общего проекта самоуправления.",
                    "The Laharabad Council", "District representatives gather to draft a common plan for self-government."),
        "roads": ("Переправы Инди", "Инженеры обследуют переправы и укрепляют дороги к ним.",
                  "Indi Crossings", "Engineers survey the crossings and reinforce the roads leading to them."),
        "defense": ("Хиндугарские учения", "Подразделения отрабатывают снабжение и связь на перевалах.",
                    "Hindugar Exercises", "Units practice resupply and communications in the passes."),
    },
}

OPTIONS = {
    "DEFAULT": ("По умолчанию", "ИИ выбирает путь по обычным весам.",
                "Default", "The AI chooses a path using the usual weights."),
    "COOPERATION": ("Сотрудничество", "ИИ выбирает сотрудничество с Бриттаном.",
                    "Cooperation", "The AI chooses to cooperate with Brittan."),
    "SELF_GOVERNMENT": ("Самоуправление", "ИИ выбирает курс на самоуправление.",
                        "Self-government", "The AI pursues self-government."),
    "REVOLUTION_SOVIET": ("Советская ставка", "ИИ готовит восстание при поддержке Советского Союза.",
                          "Soviet-backed revolution", "The AI prepares a Soviet-backed uprising."),
    "REVOLUTION_TYAMOV": ("Ставка на рейх", "ИИ готовит восстание при поддержке Тямовского рейха.",
                          "Reich-backed revolution", "The AI prepares a Tyamov Reich-backed uprising."),
}

SUBJECT = f"is_subject_of = {BRITTAN}"
INDEPENDENT = "is_subject = no"
PREFERRED = ("REVOLUTION_SOVIET", "REVOLUTION_TYAMOV")


def block(key, *parts):
    body = "\n".join(part.strip("\n") for part in parts if part)
    return f"{key} = {{\n" + "\n".join("    " + line for line in body.splitlines()) + "\n}"


def compact(key, *parts):
    return f"{key} = {{ " + " ".join(part for part in parts if part) + " }"


def unless(*parts):
    return compact("NOT" if len(parts) == 1 else "NOR", *parts)


def conditional(condition, *effects):
    return block("if", block("limit", condition), *effects)


def flag(key):
    return f"has_country_flag = {key}"


def set_flag(key):
    return f"set_country_flag = {key}"


def clear_flag(key):
    return f"clr_country_flag = {key}"


def fire(event):
    return compact("country_event", f"id = {event}")


def pp(value):
    return f"add_political_power = {value}"


def write(mod, relative, body):
    path = mod / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body.rstrip() + "\n", encoding="utf-8", newline="\n")


def history_capital(mod, tag):
    path, = (mod / "history/countries").glob(f"{tag} - *.txt")
    return re.search(r"(?m)^\s*capital\s*=\s*(\d+)", path.read_text(encoding="utf-8-sig"))[1]


def generate(mod):
    reich = {lore: tag for tag, lore in L.load_mod(mod)["tag2lore"].items()}["TMR"]
    brittan_capital = history_capital(mod, BRITTAN)
    focuses, rules, effects, triggers, decisions = [], [], [], [], []
    events = [f"add_namespace = {NAMESPACE}"]
    startup, daily, capitulation, annex = [], [], [], []
    ru, en = {}, {}

    def localize(key, title_ru, desc_ru, title_en, desc_en, suffix="_desc"):
        ru[key], en[key] = title_ru, title_en
        ru[key + suffix], en[key + suffix] = desc_ru, desc_en
        return key

    def event(event_id, words, *options, immediate="", once=False):
        ru[event_id + ".t"], en[event_id + ".t"] = words[0], words[2]
        ru[event_id + ".d"], en[event_id + ".d"] = words[1], words[3]
        entries = []
        for letter, (label_ru, label_en, script) in zip("abc", options, strict=False):
            key = event_id + "." + letter
            ru[key], en[key] = label_ru, label_en
            entries.append(block("option", f"name = {key}", script))
        events.append(block("country_event", f"id = {event_id}", f"title = {event_id}.t",
                            f"desc = {event_id}.d", "is_triggered_only = yes",
                            "fire_only_once = yes" if once else "",
                            block("immediate", immediate) if immediate else "", *entries))

    okay = ("Продолжить", "Continue", "")

    for tag, data in COUNTRIES.items():
        prefix = f"ktits_{tag.lower()}_"
        rule = prefix + "paths"
        country_name, country_name_en = data["name"]
        enclave = data["enclave"]
        capital = history_capital(mod, tag)
        # The country gates make the same lane available to only one local tree at a time.
        x = 105

        def eid(offset):
            return f"{NAMESPACE}.{data['event_base'] + offset}"

        def rule_is(option):
            return compact("has_game_rule", f"rule = {rule}", f"option = {option}")

        def ai(weight, forced, fallback=""):
            if not forced:
                return compact("ai_will_do", f"factor = {weight}")
            selected = compact("OR", *(rule_is(option) for option in forced), fallback)
            return block("ai_will_do", f"factor = {weight}",
                         block("modifier", "factor = 0", unless(rule_is("DEFAULT"), selected)),
                         block("modifier", f"factor = {300 / weight:.10g}", selected))

        def focus(key, words, offset, row, days, reward, *, parents=(), rivals=(), condition="",
                  weight=60, forced=(), fallback="", icon="political_pressure"):
            focus_id = localize(prefix + key, *words)
            focuses.append(block(
                "focus", f"id = {focus_id}", f"icon = GFX_goal_generic_{icon}",
                f"x = {x + offset}", f"y = {row}", f"cost = {days // 7}",
                compact("allow_branch", f"tag = {tag}") if not parents else "",
                compact("prerequisite", *(f"focus = {prefix + item}" for item in parents)) if parents else "",
                compact("mutually_exclusive", *(f"focus = {prefix + item}" for item in rivals)) if rivals else "",
                block("available", condition) if condition else "",
                "cancel_if_invalid = yes" if condition else "",
                ai(weight, forced, fallback), block("completion_reward", reward),
            ))

        def build_trigger(kind, locked="no"):
            return compact("capital_scope", "is_owned_by = ROOT", "is_controlled_by = ROOT",
                           compact("free_building_slots", f"building = {kind}", "size > 0",
                                   f"include_locked = {locked}"))

        def build(kind):
            return compact("capital_scope",
                           compact("add_building_construction", f"type = {kind}", "level = 1", "instant_build = yes"))

        def research(category, key):
            return compact("add_tech_bonus", f"name = {prefix + key}", "bonus = 0.5",
                           "uses = 1", f"category = {category}")

        paths = ("cooperate", "self_government", "underground")
        focus("status", ("Обсудить статус", "Правительство впервые выносит вопрос о полномочиях на открытое обсуждение.",
                         "Discuss Our Status", "The government puts the question of its authority up for public debate."),
              0, 0, 35, pp(50), weight=1000)
        focus("cooperate", ("Сотрудничество с Бриттаном", "Делегация договаривается о работе в рамках действующего порядка.",
                            "Cooperation with Brittan", "The delegation negotiates an arrangement within the existing order."),
              -4, 1, 35, "add_stability = 0.05", parents=("status",), rivals=paths[1:], condition=SUBJECT,
              weight=120, forced=("COOPERATION",))
        focus("self_government", ("Курс на самоуправление", "Местные власти требуют права самим определять порядок дел.",
                                  "Pursue Self-government", "Local authorities demand the right to run their own affairs."),
              -2, 1, 35, "add_stability = 0.05", parents=("status",), rivals=(paths[0], paths[2]),
              weight=80, forced=("SELF_GOVERNMENT",),
              fallback=compact("AND", unless(SUBJECT),
                               compact("OR", *(rule_is(o) for o in ("COOPERATION", *PREFERRED)))))
        focus("underground", ("Революционное подполье", "На рынках и станциях передают вести о готовящемся выступлении.",
                              "The Revolutionary Underground", "Word of the coming uprising passes through markets and stations."),
              3, 1, 35, pp(50), parents=("status",), rivals=paths[:2], condition=SUBJECT,
              weight=80, forced=PREFERRED, icon="major_war")

        factory = "industrial_complex" if tag == "MLN" else "arms_factory"
        focus("mission", data["mission"], -4, 2, 70, build(factory) if tag == "MLN" else "army_experience = 15",
              parents=("cooperate",), condition=SUBJECT + ("\n" + build_trigger(factory) if tag == "MLN" else ""),
              icon="trade" if tag == "MLN" else "army_doctrines")
        focus("industry", data["industry"], -4, 3, 70, research("industry", "industry") if tag == "MLN" else build(factory),
              parents=("mission",), condition=SUBJECT + ("\n" + build_trigger(factory) if tag == "AME" else ""),
              icon="scientific_exchange" if tag == "MLN" else "construct_mil_factory")
        focus("council", data["council"], -2, 2, 70, pp(100) + "\n" + conditional(
              SUBJECT, compact("add_autonomy_score", f"localization = {prefix}council", "value = 100")),
              parents=("self_government",))
        focus("treaty", (f"Договор о штате {enclave}",
                         ("Дехлагарх передаёт Джону проект соглашения о национальной территории." if tag == "MLN"
                          else "Через канцелярию Джона проходит предложение вернуть национальную территорию."),
                         f"Treaty on State {enclave}", "A proposal to return the homeland territory reaches John's office."),
              -2, 3, 35, pp(50), parents=("council",), condition=INDEPENDENT)
        focus("roads", data["roads"], -4, 0, 70, build("infrastructure"), condition=build_trigger("infrastructure"),
              weight=6, icon="construct_infrastructure")
        defense = (compact("add_doctrine_cost_reduction", f"name = {prefix}defense", "cost_reduction = 0.5",
                           "uses = 1", "category = naval_doctrine") if tag == "MLN"
                   else research("mountaineers_tech", "defense"))
        focus("defense", data["defense"], -2, 0, 70, defense, weight=3, icon="army_doctrines")

        patrons = {
            "soviet": (SOVIET, 1,
                       "Связь с советскими представителями", "Посланники согласовывают маршрут поставок.",
                       "Contact Soviet Representatives", "Envoys agree on a supply route.",
                       "Обучить добровольцев", "Инструкторы помогают добровольцам наладить связь между отрядами.",
                       "Train the Volunteers", "Instructors help the volunteer detachments set up communications."),
            "tyamov": (reich, 5,
                       "Связь с представителями рейха", "Делегаты запрашивают помощь для местных отрядов.",
                       "Contact Reich Representatives", "Delegates request aid for local detachments.",
                       "Создать полевые штабы", "Офицеры составляют планы связи и снабжения на первые дни восстания.",
                       "Establish Field Headquarters", "Officers draw up communications and supply plans for the first days of the uprising."),
        }

        def eligible(patron_tag):
            return f"country_exists = {patron_tag}\n" + compact(patron_tag, unless(f"has_war_with = {tag}"))

        for index, (patron, details) in enumerate(patrons.items()):
            partner, column, *words = details
            other = "tyamov" if patron == "soviet" else "soviet"
            pick = f"patron_{patron}"
            fallback = block("AND", rule_is("REVOLUTION_" + other.upper()),
                             unless(block("AND", eligible(patrons[other][0]))))
            patron_words = (
                "Ставка на Советский Союз", "Связные ищут поддержки у тех, кто готов помочь сопротивлению.",
                "Turn to the Soviet Union", "Couriers seek support from those willing to help the resistance.",
            ) if patron == "soviet" else (
                "Ставка на Тямовский рейх", "Делегация предлагает рейху поддержать восстание.",
                "Turn to the Tyamov Reich", "A delegation asks the Reich to support the uprising.",
            )
            focus(pick, patron_words, column, 2, 35,
                  "\n".join((pp(25), clear_flag(PATRON + other), set_flag(PATRON + patron))),
                  parents=("underground",), rivals=(f"patron_{other}",), condition=eligible(partner),
                  forced=("REVOLUTION_" + patron.upper(),), fallback=fallback, icon="alliance")

            request_id = eid(7 + index)
            send_request = conditional(eligible(partner), block(partner, fire(request_id)))
            focus(f"contact_{patron}", words[:4], column, 3, 35, "army_experience = 5\n" + send_request,
                  parents=(pick,), icon="alliance")
            focus(f"prepare_{patron}", words[4:], column, 4, 35, "army_experience = 10",
                  parents=(f"contact_{patron}",), icon="army_doctrines")

            aid_valid = f"country_exists = {tag}\n" + compact(
                tag, SUBJECT, flag(PATRON + patron), unless(f"has_war_with = {partner}"))
            aid_ready = aid_valid + "\n" + compact("has_equipment", "infantry_equipment > 499")
            aid_send = compact("send_equipment", f"target = {tag}", "type = infantry_equipment", "amount = 500")
            accept = (block("trigger", aid_ready)
                      + "\n" + block("ai_chance", "base = 70")
                      + "\n" + conditional(aid_ready, aid_send, block(tag, fire(eid(9))))
                      + "\n" + block("else", conditional(f"country_exists = {tag}", block(tag, fire(eid(10))))))
            refuse = block("ai_chance", "base = 30") + "\n" + conditional(
                f"country_exists = {tag}", block(tag, fire(eid(10))))
            event(request_id, (
                "Запрос от подполья Иракута",
                f"В посольстве ждут связные из страны «{country_name}». Им нужно пятьсот единиц пехотного снаряжения для местных отрядов.",
                "Request from the Irakut Underground",
                f"Couriers from {country_name_en} are waiting at the embassy. The local detachments need five hundred units of infantry equipment.",
            ), ("Отправить снаряжение", "Send the equipment", accept), ("Отклонить", "Decline", refuse))

        event(eid(9), (
            "Снаряжение прибыло", "Первая партия ящиков уже на складе. Связные передают отрядам адреса пунктов выдачи.",
            "The Equipment Has Arrived", "The first crates have reached the depot. Couriers pass on the locations of the distribution points.",
        ), okay)
        event(eid(10), (
            "Поставок не будет", "Ответ из-за границы короток. Отрядам придётся рассчитывать на собственные склады.",
            "No Shipment", "The reply from abroad is brief. The detachments will have to rely on their own stockpiles.",
        ), okay)

        focus("uprising", ("Поднять восстание", "Подполье выступает открыто, а правительство разрывает подчинение Джону.",
                           "Launch the Uprising", "The underground comes into the open and the government breaks with John."),
              3, 5, 35, fire(eid(1)), parents=("prepare_soviet", "prepare_tyamov"),
              condition=f"{prefix}can_revolt = yes", icon="major_war")

        intro_ru, story_ru, intro_en, story_en = data["intro"]
        event(eid(0), (
            intro_ru, story_ru + " В столице обсуждают сотрудничество с Бриттаном, самоуправление и восстание.",
            intro_en, story_en + " The capital weighs cooperation with Brittan, self-government, and revolt.",
        ), okay, once=True)
        startup.append(conditional(f"country_exists = {tag}", block(tag, fire(eid(0)))))

        rule_title = f"KTITS_RULE_{tag}_PATHS"
        localize(rule_title, f"Политический путь: {country_name}", f"Выбор политического пути ИИ страны «{country_name}».",
                 f"Political Path: {country_name_en}", f"Choose the AI political path for {country_name_en}.", suffix="_DESC")
        rule_entries = []
        for option, words in OPTIONS.items():
            key = localize(f"{rule_title}_{option}", *words, suffix="_DESC")
            rule_entries.append(
                compact("default" if option == "DEFAULT" else "option", f"name = {option}",
                        f'text = "{key}"', f'desc = "{key}_DESC"', "" if option == "DEFAULT" else "allow_achievements = no"))
        rules.append(block(rule, f'name = "{rule_title}"', 'group = "RULE_GROUP_AI_BEHAVIOR"', *rule_entries))

        add_treaty(tag, country_name, country_name_en, enclave, prefix, eid, localize, event, okay,
                   triggers, decisions, daily)
        add_uprising(tag, country_name, country_name_en, capital, brittan_capital, enclave,
                     prefix, eid, localize, event, okay, triggers, effects, decisions, daily,
                     capitulation, annex)

    generic = mod / "common/national_focus/generic.txt"
    source = generic.read_text(encoding="utf-8", newline="")
    begin, end = f"\t# BEGIN {MARKER}", f"\t# END {MARKER}"
    nl = "\r\n" if "\r\n" in source else "\n"
    focus_block = nl.join([begin, *("    " + row for focus_text in focuses for row in focus_text.splitlines()), end, ""])
    pattern = r"(?ms)^" + re.escape(begin) + r"\r?\n.*?^" + re.escape(end) + r"\r?\n"
    updated, replacements = re.subn(pattern, lambda _: focus_block, source, count=1)
    if not replacements:
        place = source.rindex("}")
        updated = source[:place] + focus_block + source[place:]
    generic.write_text(updated, encoding="utf-8", newline="")

    for directory, bodies in (("game_rules", rules), ("scripted_effects", effects), ("scripted_triggers", triggers)):
        write(mod, f"common/{directory}/{NAMESPACE}.txt", "\n\n".join(bodies))
    write(mod, f"common/decisions/{NAMESPACE}.txt", block("political_actions", *decisions))
    write(mod, f"common/on_actions/{NAMESPACE}.txt", block(
        "on_actions", block("on_startup", block("effect", *startup)),
        block("on_daily", block("effect", *daily)),
        block("on_capitulation", block("effect", *capitulation)),
        block("on_annex", block("effect", *annex)),
    ))
    write(mod, f"events/{NAMESPACE}.txt", "\n\n".join(events))
    for lang, entries in (("russian", ru), ("english", en)):
        directory = mod / "localisation" / lang
        directory.mkdir(parents=True, exist_ok=True)
        L.write_yml(str(directory / f"{NAMESPACE}_l_{lang}.yml"), lang, entries.items())
    print(f"Irakut paths: {len(focuses)} focuses, {len(events) - 1} events, {len(rules)} AI game rules")


def add_treaty(tag, name, name_en, enclave, prefix, eid, localize, event, okay, triggers, decisions, daily):
    pending = prefix + "treaty_pending"
    cooldown = prefix + "treaty_refused"
    valid = prefix + "treaty_possible = yes"
    from_brittan = compact(str(enclave), f"is_owned_by = {BRITTAN}", f"is_controlled_by = {BRITTAN}")
    triggers.append(block(prefix + "treaty_possible", INDEPENDENT, "has_war = no",
                          f"country_exists = {BRITTAN}", compact(BRITTAN, "has_war = no"), from_brittan))
    decision_id = localize(prefix + "request_enclave",
                           f"Предложить вернуть штат {enclave}",
                           "Дипломаты передадут в канцелярию Джона проект возвращения национальной территории.",
                           f"Request the Return of State {enclave}",
                           "Diplomats will take a proposal to return the homeland territory to John's office.")
    decisions.append(block(
        decision_id, "cost = 25",
        block("visible", f"tag = {tag}", f"has_completed_focus = {prefix}treaty",
              f"country_exists = {BRITTAN}", compact(str(enclave), f"is_owned_by = {BRITTAN}")),
        block("available", valid, unless(flag(pending), flag(cooldown))),
        compact("ai_will_do", "factor = 30"),
        block("complete_effect", set_flag(pending), block(BRITTAN, fire(eid(4)))),
    ))
    daily.append(conditional(
        f"tag = {tag}\n{flag(pending)}\n" + unless(valid),
        clear_flag(pending), fire(eid(11)),
    ))

    waiting = compact(tag, flag(pending))
    can_accept = compact(tag, flag(pending), valid)
    accept = "\n".join((
        block("trigger", can_accept),
        compact("ai_chance", "base = 30"),
        conditional(can_accept, block(tag, clear_flag(pending), f"transfer_state = {enclave}", fire(eid(5)))),
    ))
    refuse = "\n".join((
        compact("ai_chance", "base = 70"),
        conditional(waiting, block(tag, clear_flag(pending),
                                   conditional(valid, compact("set_country_flag", f"flag = {cooldown}", "days = 365"),
                                               fire(eid(6))),
                                   block("else", fire(eid(11))))),
    ))
    event(eid(4), (
        f"Запрос о штате {enclave}", f"Делегация страны «{name}» передала Джону предложение о возвращении национальной территории.",
        f"Request on State {enclave}", f"A delegation from {name_en} has delivered a proposal to John for the return of its homeland territory.",
    ), ("Вернуть штат", "Return the state", accept), ("Отклонить предложение", "Decline the proposal", refuse))
    event(eid(5), (
        f"Штат {enclave} возвращён", "Джон утвердил соглашение. Местные власти готовятся принять дела у бриттанской администрации.",
        f"State {enclave} Returned", "John approved the agreement. Local authorities are preparing to take over from the Brittann administration.",
    ), okay)
    event(eid(6), (
        "Бриттан отклонил предложение", "Из канцелярии Джона пришёл отказ. Дипломаты отложили бумаги до следующего года.",
        "Brittan Declines the Proposal", "John's office has refused. The diplomats shelve their papers until next year.",
    ), okay)
    event(eid(11), (
        "Переговоры прерваны", "Обстоятельства изменились, пока бумаги лежали у Джона. Предложение отозвано.",
        "Negotiations Interrupted", "Circumstances changed while the papers were with John. The proposal has been withdrawn.",
    ), okay)


def add_uprising(tag, name, name_en, capital, brittan_capital, enclave, prefix, eid, localize, event,
                 okay, triggers, effects, decisions, daily, capitulation, annex):
    at_war = f"has_war_with = {BRITTAN}"
    no_other_war = unless(compact("any_enemy_country", unless(f"tag = {BRITTAN}")))
    brittan_no_other_war = compact(BRITTAN, unless(compact("any_enemy_country", unless(f"tag = {tag}"))))
    can_revolt = prefix + "can_revolt"
    won = prefix + "settle_victory"
    lost = prefix + "settle_defeat"
    outcome = prefix + "war_outcome"
    battle_won = prefix + "defeated_brittan"
    battle_lost = prefix + "lost_to_brittan"
    recognition = prefix + "independence_recognized"
    core_occupation = compact(str(enclave), f"is_owned_by = {BRITTAN}", f"is_controlled_by = {tag}")
    isolated = no_other_war + "\n" + brittan_no_other_war
    clean = "\n".join(map(clear_flag, (ACTIVE, TOOK_ENCLAVE, battle_won, battle_lost, recognition)))

    triggers.append(block(
        can_revolt, SUBJECT, "has_war = no", "has_capitulated = no", unless(flag(ACTIVE)),
        unless(f"has_non_aggression_pact_with = {BRITTAN}"),
        compact(BRITTAN, "has_war = no", INDEPENDENT, "has_capitulated = no"),
        compact("OR", "is_in_faction = no", compact("AND", "is_faction_leader = no",
                                                    f"is_in_faction_with = {BRITTAN}")),
    ))

    def autonomy(level):
        return compact(BRITTAN, compact("set_autonomy", f"target = {tag}", f"autonomy_state = {level}",
                                       "end_wars = no", "end_civil_wars = no", "keep_subjects = yes"))

    leave = conditional(f"is_in_faction_with = {BRITTAN}", "leave_faction = yes")
    declare = conditional(INDEPENDENT + "\n" + unless(f"is_in_faction_with = {BRITTAN}"),
                          compact("declare_war_on", f"target = {BRITTAN}", "type = annex_everything"),
                          conditional(at_war, set_flag(ACTIVE)))
    start = conditional(f"{can_revolt} = yes", autonomy("autonomy_free"), leave, declare)
    event(eid(1), (
        "Восстание против Бриттана", "На станциях передают последний приказ. Правительство объявляет о разрыве с Бриттаном, а отряды подполья занимают свои позиции.",
        "Uprising Against Brittan", "The last order goes through the stations. The government breaks with Brittan and the underground detachments move into position.",
    ), okay, immediate=start, once=True)
    event(eid(2), (
        "Независимость закреплена", "В столице зачитывают условия мира. С этого дня местное правительство ведёт свои дела самостоятельно.",
        "Independence Secured", "The peace terms are read out in the capital. From this day the government will run its own affairs.",
    ), okay)
    event(eid(3), (
        "Возвращение Бриттана", "Правительство принимает бриттанские условия. В столицу снова прибывают чиновники прежней администрации.",
        "Brittan Returns", "The government accepts Brittanian terms. Officials of the former administration arrive in the capital again.",
    ), okay)
    event(eid(12), (
        "Конец войны за независимость", "Огонь стих, а вопрос о будущем региона теперь решают условия мира.",
        "End of the War of Independence", "The guns fall silent. The terms of peace will now decide the region's future.",
    ), okay)
    event(eid(13), (
        "Бриттан признал независимость",
        "Из Большого Джона пришло распоряжение прекратить огонь. Канцелярия Бриттана признаёт право местного правительства распоряжаться своими делами.",
        "Brittan Recognizes Independence",
        "An order to cease fire has arrived from Great John. Brittan's cabinet recognizes the local government's right to run its own affairs.",
    ), okay)

    active_revolt = compact(tag, flag(ACTIVE), INDEPENDENT, at_war)
    recognize = "\n".join((f"tag = {BRITTAN}", f"country_exists = {tag}", active_revolt,
                           compact(tag, no_other_war, unless(flag(recognition))), brittan_no_other_war))
    decision_id = localize(
        prefix + "brittan_recognize_independence",
        f"Признать независимость страны «{name}»",
        "Канцелярия Джона готовит ноту о признании и приказ гарнизонам сложить оружие.",
        f"Recognize the Independence of {name_en}",
        "John's office prepares a note of recognition and orders the garrisons to lay down their arms.",
    )
    decisions.append(block(
        decision_id, "cost = 0",
        compact("allowed", f"original_tag = {BRITTAN}"),
        block("visible", f"tag = {BRITTAN}", f"country_exists = {tag}", active_revolt),
        block("available", recognize),
        compact("ai_will_do", "factor = 0"),
        block("complete_effect", conditional(recognize, block(
            tag, compact("set_country_flag", f"flag = {recognition}", "days = 7"),
            compact("white_peace", f"tag = {BRITTAN}"),
            conditional(unless(at_war), f"{outcome} = yes"),
        ))),
    ))

    # Capture the state controller before white peace restores the pre-war occupation.
    # Finish only after the two tags stop fighting, as white peace may be ineffective in a wider war.
    effects.append(block(won,
                         conditional(core_occupation, set_flag(TOOK_ENCLAVE)),
                         conditional(at_war, compact("white_peace", f"tag = {BRITTAN}")),
                         conditional(unless(at_war), f"{outcome} = yes")))
    effects.append(block(lost,
                         conditional(at_war, compact(BRITTAN, compact("white_peace", f"tag = {tag}"))),
                         conditional(unless(at_war), f"{outcome} = yes")))
    effects.append(block(outcome,
                         conditional(flag(recognition) + "\n" + INDEPENDENT,
                                     clean, "ktits_powder_irakut_revolution_won = yes", fire(eid(13))),
                         block("else_if", block("limit", SUBJECT), clean, fire(eid(3))),
                         block("else_if",
                               block("limit", flag(battle_lost), isolated, INDEPENDENT,
                                     f"country_exists = {BRITTAN}", compact(BRITTAN, INDEPENDENT)),
                               clean, autonomy("autonomy_puppet"), fire(eid(3))),
                         block("else_if", block("limit", flag(battle_won), INDEPENDENT),
                               conditional(flag(TOOK_ENCLAVE) + "\n" + compact(
                                   str(enclave), f"is_owned_by = {BRITTAN}",
                                   compact("OR", f"is_controlled_by = {BRITTAN}", f"is_controlled_by = {tag}")),
                                           f"transfer_state = {enclave}"),
                               clean, "ktits_powder_irakut_revolution_won = yes", fire(eid(2))),
                         block("else", clean, fire(eid(12)))))

    win_capital = compact(str(brittan_capital), f"is_owned_by = {BRITTAN}", f"is_controlled_by = {tag}")
    lose_capital = compact(str(capital), f"is_owned_by = {tag}", f"is_controlled_by = {BRITTAN}")
    daily.append(conditional(
        f"tag = {tag}\n{flag(ACTIVE)}",
        conditional(at_war + "\n" + INDEPENDENT + "\n" + isolated,
                    conditional(compact("OR", flag(battle_lost), lose_capital),
                                clear_flag(battle_won), set_flag(battle_lost), f"{lost} = yes"),
                    block("else_if", block("limit", compact("OR", flag(battle_won), win_capital)),
                          set_flag(battle_won), f"{won} = yes")),
        block("else_if", block("limit", unless(at_war)), f"{outcome} = yes"),
    ))

    # Only the direct victor and loser qualify. In a combined war, leave the
    # peace conference to the game and use its eventual ownership and subjection.
    capitulation.append(conditional(
        f"tag = {BRITTAN}\n" + compact("FROM", f"tag = {tag}", flag(ACTIVE), INDEPENDENT, at_war, no_other_war)
        + "\n" + unless(compact("any_enemy_country", unless(f"tag = {tag}"))),
        block("FROM", set_flag(battle_won), f"{won} = yes"),
    ))
    capitulation.append(conditional(
        f"tag = {tag}\n{flag(ACTIVE)}\n{at_war}\n{no_other_war}\n"
        + compact("FROM", f"tag = {BRITTAN}", unless(compact("any_enemy_country", unless(f"tag = {tag}")))),
        clear_flag(battle_won), set_flag(battle_lost), f"{lost} = yes",
    ))
    annex.append(conditional(compact("FROM", f"tag = {tag}", flag(ACTIVE)), block("FROM", clean)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mod", type=Path, default=Path(L.DEFAULT_MOD))
    generate(parser.parse_args().mod)
