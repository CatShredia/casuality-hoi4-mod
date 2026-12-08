"""Starting borders: proposed IDs/names, documented in docs/lore/Invented-Lore.md."""

KYT = {
    "AFR": ("Кытай", "Чжао Лун-Тай", [4, 156, 243, 286, 440]),
    "X01": ("Тяньчжао", "Линь Цзянь-Юй", [63, 153, 236, 327, 445, 682]),
    "X02": ("Чжаотай", "Фэн Шань-Ли", [127, 239, 274, 306, 421, 455, 470]),
    "X03": ("Юйчжао", "Сунь Го-Жэнь", [45, 68, 97, 198, 244, 359, 364]),
    "X04": ("Сичэн", "Ма Юнь-Хай", [36, 109, 135, 139, 293, 299]),
    "X05": ("Шаньцзин", "Чэнь Дун-Хай", [31, 231, 253, 330, 339]),
    "X06": ("Республика Гунчань Чжуи", "Лян Бэй-Шань", [1, 55, 92, 133, 312, 409]),
    "X07": ("Ситай", "Хуан Нань-Фу", [99, 131, 324, 333, 382]),
    "X08": ("Сихай", "У Цзянь-Лин", [169, 233, 307, 372, 411, 452]),
    "X09": ("Фэнхай", "Чжоу Хэ-Пин", [15, 123, 403, 420, 427]),
}

# Recruitment centers and existing garrisons chosen for the two unification armies.
KYTAI_RESERVES = {
    "AFR": ("Бэйчжао", (2570, 4488, 3057), (23, 1608, 4491)),
    "X06": ("Чжаочэна", (3436, 1402), (3437, 664, 4232)),
}

from musi_enclave_data import MUSI_ENCLAVES

# Existing one-province states in the two Brittan subjects, and the new Musi cuts.
ENCLAVES = {679: ("AME", "TEZ"), 480: ("MLN", "TEZ"), **MUSI_ENCLAVES}
