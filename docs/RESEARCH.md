# Почему выбран этот состав

Дата отбора: 8 декабря 2026. База закреплена: Calamity2.2.4, Terraria1.4.4.9,
tModLoader2026.10.3.1. Перечень в популярном обзоре не даёт разрешения смешивать
все крупные моды в одном мире.

## Обзоры для поиска кандидатов

- [Подборка контентных модов 2026](https://www.itechguides.com/best-terraria-content-mods-to-play-in-2026/)
- [Best Terraria Mods](https://afkjournal.com/guides/best-terraria-mods)

## Первичные источники решения

- [Calamity: Community mods](https://calamitymod.wiki.gg/wiki/Community_mods)
  рассматривает Fargo QoL в окружении Calamity.
- [Fargo’s Mutant](https://steamcommunity.com/sharedfiles/filedetails/?id=2570931073):
  выбран только Mutant, без автоматического Souls. Реальная версия3.3.6.7
  извлечена из скачанного .tmod; рекламное описание3.3.5 не использовано как pin.
- [Ore Excavator](https://steamcommunity.com/sharedfiles/filedetails/?id=2565639705):
  официальный преемник VeinMiner; выбран контейнер0.8.9 с авторским русским ресурсом.
- [Census upstream](https://github.com/JavidPack/Census/tree/6d5f50a71d949999943e7941ace5a2c0cef29a08):
  наш небольшой ресурс и patch привязаны к точному commit.

## Проверки состава

У двух новых .tmod прочитаны build info, modReferences, RU/EN HJSON и имена
типов конфигурации. По одному контейнеру на мод; никаких старых дубликатов из
Workshop. Серверный состав Simundis этими двумя локальными модами не меняется.
Конфиги ограничивают автоматическую добычу и самые сильные удобства Fargo.

## Что не добавлено

Fargo’s Souls, Thorium и Infernum требуют отдельной оценки прогрессии и профиля.
[tOptimization](https://github.com/b1nt1n/tOptimization) найден как альфа0.41.0;
его целевые ссылки на другую tML/Calamity не доказывают совместимость с2.2.4.
Понижать текущую игру для такого кандидата не требуется.
