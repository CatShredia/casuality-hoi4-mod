"""Grid positions for Brittan's political, military and naval focus groups."""

CORE = {
    "course": (15, 0, "political_pressure"),
    "empire": (4, 1, "trade"),
    "imports": (6, 2, "trade"),
    "defence": (16, 1, "army_doctrines"),
    "factories": (16, 2, "construct_mil_factory"),
    "industry": (18, 3, "production"),
    "routes": (27, 1, "navy_doctrines_tactics"),
    "escorts": (27, 2, "navy_anti_submarine"),
}

# Entries follow the order of the Brittan tracks in country_focus_expansion_data.
TRACKS = (
    (2, "political_pressure"),       # Colonial administration
    (4, "trade"),                    # Imperial commerce
    (6, "construct_civ_factory"),   # Processing and infrastructure
    (13, "army_doctrines"),          # Land defence
    (16, "construct_mil_factory"),   # Rearmament
    (18, "production"),              # Research and industry
    (24, "trade"),                   # Merchant navy
    (27, "navy_anti_submarine"),      # Escorts
    (30, "construct_naval_dockyard"), # Shipyards
    (21, "air_fighter"),             # Air defence
    (33, "navy_doctrines_tactics"),   # Ocean fleet
    (10, "political_pressure"),      # Cabinet and civil defence
)

CONTINUOUS_Y = 1800
