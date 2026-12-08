# Авторы, перевод и права

Игра и сторонние моды принадлежат их авторам. Этот проект описывает совместный состав и собственные изменения.

| Компонент | Автор / происхождение |
| --- | --- |
| [Calamity Mod](https://steamcommunity.com/sharedfiles/filedetails/?id=2824688072) | Calamity Mod Team |
| [Calamity Mod Music](https://steamcommunity.com/sharedfiles/filedetails/?id=2824688266) | Calamity Mod Music contributors |
| [Calamity Russian](https://steamcommunity.com/sharedfiles/filedetails/?id=2831360228) | Авторы Calamity Russian; дополнительный слой проекта |
| [Boss Checklist](https://steamcommunity.com/sharedfiles/filedetails/?id=2669644269) | Jopojelly и участники Boss Checklist |
| [Magic Storage](https://steamcommunity.com/sharedfiles/filedetails/?id=2563309347) | Авторы Magic Storage |
| [Serous Common Lib](https://steamcommunity.com/sharedfiles/filedetails/?id=2908170107) | Serous |
| [Recipe Browser](https://steamcommunity.com/sharedfiles/filedetails/?id=2619954303) | Jopojelly и участники Recipe Browser |
| [Census](https://steamcommunity.com/sharedfiles/filedetails/?id=2687866031) | JavidPack и участники Census; RU1 проекта |
| [Ore Excavator](https://steamcommunity.com/sharedfiles/filedetails/?id=2565639705) | CrazyContraption |
| [Fargo’s Mutant Mod](https://steamcommunity.com/sharedfiles/filedetails/?id=2570931073) | Fargowilta, Terry N. Muse, Javyz и участники |

## Наш вклад

Отбор конкретных совместимых версий, проверка контейнеров и конфликтов, изоляция профилей, настройки, манифесты и документация. Конкретные переводческие изменения перечислены в README; авторские русские ресурсы не выдаются за новые переводы проекта.

## Распространение

В репозитории размещаются собственные инструменты, параметры, контрольные суммы и патчи. Авторские Workshop-пакеты загружаются владельцем игры с исходных страниц. Публикация манифеста или короткого патча не передаёт прав на чужой полный мод. Платные игровые библиотеки и личные сохранения не включены.

Census: upstream JavidPack/Census, commit6d5f50a71d949999943e7941ace5a2c0cef29a08. Явная лицензия на весь чужой исходник в изученной версии не найдена; публикуются только наши переводческие файлы и patch. Calamity Russian, RU-ресурсы Ore Excavator и Fargo остаются работой своих авторов.

## Восстановленный исходник Calamity C478-RU1

Project tRU / Calamity Russian принадлежит авторам Workshop 2831360228.
Simundis публикует отдельно 190 своих дополнительных русских строк:185 ключей
Calamity и пять ключей Boss Checklist, Magic Storage и Serous Common Lib.
Исходный авторский перевод, DLL и634 ресурса контейнера не распространяются
отдельным зеркалом. Наш воспроизводящий код использует описание формата
tModLoader и сохраняет оригинальные данные побайтно. Собственные добавленные
тексты и инструменты входят в MIT-область этого репозитория; права авторов
основных модов сохраняются.

Описание формата контейнера: [tModLoader TmodFile.cs, v2026.10.3.1](https://github.com/tModLoader/tModLoader/blob/v2026.10.3.1/patches/tModLoader/Terraria/ModLoader/Core/TmodFile.cs).
Наш читатель реализует ограниченную проверку заголовка и ресурсов; исходный
файл формата закреплён SHA-256 `e8a6811e96812c313e2e8cf71efaed7aeb36645424804062e8ce42c4aff8548d`.
