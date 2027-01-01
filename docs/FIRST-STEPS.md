# EDWall Standard · First steps

**v2027.01.01.2 · Linux PC · Edge or Chrome · Training data only**

1. In a Python 3.14 environment install requirements.txt. Use `python soma_server.py ./training init` once, then `python soma_server.py ./training serve`. Open the printed URL and sign in with your personal key.
2. Check an equipment class, units, tag format and required properties for the project stage. Check range boundaries and overlaps. Submit corrections as a new revision for independent review.
3. Send the published revision to Audit. Select EDWall-3D for a model export and keep all tables together. Confirm the project and revision at the destination.

Keep original files and work in a new folder. Before installing, compare each download with SHA256SUMS.txt from the same release. If your administrator has already started the server, open the supplied address in your browser. Use your own account. The exchange checks are included.

## Первые шаги

**v2027.01.01.2 · ПК с Linux · Edge или Chrome · Учебные данные**

1. Для запуска сервера распакуйте архив, создайте среду Python 3.14 и установите зависимости командой `python -m pip install -r requirements.txt`. Для нового хранилища выполните `python soma_server.py ./training init`, затем `python soma_server.py ./training serve`. Откройте выведенный адрес. Для входа нужен персональный ключ.
2. Откройте класс оборудования. Сопоставьте его свойства, единицы измерения, маску тега и обязательность по стадии проекта. При работе с диапазонами проверьте границы и пересечения. Если диапазон отклонён, сохраните отказ и оформите новую редакцию.
3. Передайте редакцию на проверку другому сотруднику. Для Audit используйте опубликованную редакцию. При экспорте для модели выберите получателя **EDWall-3D**. Сохраните весь набор таблиц вместе и сверьте проект с получателем.
4. В отдельном приложении Portable для первой тренировки можно выбрать **Открыть пример без папки**. Этот пример не создаёт серверную учётную запись.

Сохраните оригиналы, работайте в новой папке. Если сервер уже развёрнут, откройте адрес от администратора и используйте свою учётную запись. Проверки обмена встроены. При самостоятельной установке скачайте файлы одного выпуска и проверьте их командой `sha256sum -c SHA256SUMS.txt`. Для полной проверки в каталоге должны быть все файлы из описи.

## Spatial Studio

Choose **Spatial Studio**. Select a project and revision, then check the class and range in the requirements matrix. Review affected rows before publishing. Preserve the published file for the receiving team.

Выберите **Spatial Studio**, проект и редакцию. В матрице требований проверьте класс и диапазон. Перед публикацией просмотрите затронутые строки. Сохраните опубликованный файл для получателей.

## Releases · Выпуски

[Standard](https://github.com/Kivian-hub/EDWall-Standard/releases/tag/v2027.01.01.2) · [Audit](https://github.com/Kivian-hub/EDWall-Audit/releases/tag/v2027.01.01.2) · [3D](https://github.com/Kivian-hub/EDWall-3D/releases/tag/v2027.01.01.2) · [Handover](https://github.com/Kivian-hub/EDWall-Handover/releases/tag/v2027.01.01.2) · [Hub](https://github.com/Kivian-hub/EDWall-Hub/releases/tag/v2027.01.01.2)
