# EDWall Standard · Первый запуск / First steps

[Русский](#ru) · [English](#en) · [Все версии / All downloads](DOWNLOADS.md) · [Windows & Portable v2027.01.02.2](https://github.com/Kivian-hub/EDWall-Standard/releases/tag/v2027.01.02.2)

<a id="ru"></a>

## Согласуйте требования к оборудованию

Для центробежного насоса сравните, в какой редакции расчётная температура стала обязательной. На входе нужны класс, стадия и перечень свойств. Опубликованные правила используют в Audit.

### Первая задача в Portable

1. Скачайте [архив Portable](https://github.com/Kivian-hub/EDWall-Standard/releases/download/v2027.01.02.2/EDWall-Standard-Portable.zip).
2. В Проводнике нажмите **Извлечь все**.
3. Выберите новую папку с правом записи.
4. Откройте `EDWall-Standard Portable.html` в Microsoft Edge.
5. Выберите русский язык.
6. Нажмите **Открыть или создать папку проекта**.
7. Выберите пустую папку для упражнения.
8. Разрешите запись в неё.
9. Нажмите **Пример модели**.
10. Выберите **Редакции**.
11. Оставьте R1 слева и текущую R2 справа.
12. Нажмите **Сравнить**.
13. Введите `DES_T` в поле поиска над таблицей.

В R2 расчётная температура насоса стала обязательной на стадии базового проектирования (FEED). Изменились два поля одной записи, включая обоснование выбора уплотнения.

![В R2 расчётная температура насоса стала обязательной на стадии базового проектирования (FEED). Изменились два поля одной записи, включая обоснование выбора уплотнения.](images/windows-practice-ru.png)

При работе без папки перезагрузка сбрасывает пример. Нажмите **Закрыть папку проекта** перед выходом. Для продолжения откройте ту же папку. Копируйте её целиком, включая скрытый файл истории. Передайте коллеге только утверждённую редакцию правил.

### [Windows x64](https://github.com/Kivian-hub/EDWall-Standard/releases/download/v2027.01.02.2/EDWall-Standard-Server.zip)

Для версии v2027.01.02.2 нужен [компонент Microsoft Visual C++ v14 x64](https://learn.microsoft.com/ru-ru/cpp/windows/latest-supported-vc-redist/). Если окно сразу закрывается, обратитесь к администратору. В Windows-архиве v2027.01.02.2 администратор выполняет начальную настройку по README.md внутри архива. Получите у него адрес и личный ключ. Откройте адрес в браузере. Введите свой ключ. Для резервной копии остановите сервер и сохраните его папку данных.

### [Все пять приложений](https://github.com/Kivian-hub/EDWall-Hub/releases/download/v2027.01.02.2/EDWall-Portable.zip)

1. Распакуйте EDWall-Portable.zip в отдельную папку.
2. Откройте EDWall.html рядом с папкой Apps.
3. Нажмите **Подключить папку Apps**.
4. В окне выбора укажите соседнюю папку Apps. Проверьте, что найдены четыре приложения.
5. Откройте нужное приложение из Hub. Если доступна только **Проверить копию папки**, повторите проверку после каждого изменения.

Audit.html и Standard.html в корне открывают примеры. Не переименовывайте папки в Apps. У Audit имя папки rc8 сохранено для переходов из 3D. Само приложение в этом комплекте имеет версию rc10.

### Если что-то пошло не так

Если виден текст страницы, выберите **Открыть с помощью → Microsoft Edge**. Если файл не найден, распакуйте весь архив заново. Проверьте **Загрузки** через **Ctrl+J**. При отказе в доступе сообщите администратору проект и редакцию. Пароль или ключ не пересылайте.

### Совместная проверка и обновление

Portable работает без сети после скачивания. Для именного решения нужен доступ к серверу организации. Передайте разрешённый файл через согласованный канал. Получатель входит под своим именем, сверяет проект и редакцию, возвращает квитанцию и отдельное решение. Сохраните их вместе с исходной редакцией. Отзыв серверных прав не удаляет скачанные копии.

Перед обновлением закройте приложение. Скопируйте рабочие данные отдельно. Распакуйте новую версию в другую папку. Откройте копию и сверьте знакомый тег, редакцию и вложение. Сохраните прежнюю версию для возврата. Чтобы удалить Portable, удалите только папку программы после проверки копии.

[Администратору](SERVER.md) · [Разработчику](../CONTRIBUTING.md)

<a id="en"></a>

## Define equipment requirements

Compare two revisions to see when design temperature became mandatory for a centrifugal pump. Start with the class, stage and property list. Audit uses the published rules.

### First task in Portable

1. Download the [Portable ZIP](https://github.com/Kivian-hub/EDWall-Standard/releases/download/v2027.01.02.2/EDWall-Standard-Portable.zip).
2. In File Explorer, choose **Extract All**.
3. Choose a new writable folder.
4. Open `EDWall-Standard Portable.html` in Microsoft Edge.
5. Select **Open or create a project folder**.
6. Choose an empty practice folder.
7. Allow write access.
8. Select **Sample model**.
9. Select **Revisions**.
10. Keep R1 on the left and the current R2 on the right.
11. Select **Compare**.
12. Type `DES_T` in the search field above the table.

At front-end engineering design (FEED), revision R2 requires pump design temperature for seal selection. The comparison shows two changed fields in one record.

![At front-end engineering design (FEED), revision R2 requires pump design temperature for seal selection. The comparison shows two changed fields in one record.](images/windows-practice-en.png)

The temporary example without a folder resets on reload. Select **Close project folder** before leaving. Reopen the same folder to resume. Back up the whole folder including hidden history. Send only the published rules to a colleague.

### [Windows x64](https://github.com/Kivian-hub/EDWall-Standard/releases/download/v2027.01.02.2/EDWall-Standard-Server.zip)

For v2027.01.02.2 ask your administrator to check [Microsoft Visual C++ v14 x64](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist/) if the window closes immediately. The Windows archive for v2027.01.02.2 requires an administrator to follow README.md inside the archive. Obtain the server address and your personal key. Open the address in your browser. Enter the key. Stop the server before backing up its data directory.

### [All five applications](https://github.com/Kivian-hub/EDWall-Hub/releases/download/v2027.01.02.2/EDWall-Portable.zip)

1. Extract EDWall-Portable.zip to a separate folder.
2. Open EDWall.html beside Apps.
3. Select **Connect Apps folder**.
4. Choose the adjacent Apps folder. Check that all four applications appear.
5. Open an application from Hub. If only **Check a folder copy** is available, repeat the check after any changes.

Audit.html and Standard.html at the top level are examples. Keep the Apps folder names intact. The rc8 folder name preserves the link from 3D. The bundled Audit application is rc10.

### Troubleshooting

If the file opens as text, choose **Open with → Microsoft Edge**. For missing files extract the full ZIP again. Check **Downloads** with **Ctrl+J**. If access is denied, tell your administrator the project and revision. Keep passwords and keys private.

### Review and updates

Portable works offline after download. Named decisions require access to your organization’s server. Use the approved channel to send the permitted file. The recipient signs in, checks the project and revision, and returns a receipt and a separate decision. Keep both with the source revision. Revoking server access cannot recall downloaded copies.

Close the app before updating. Back up working data separately. Extract the new version to a different folder. Open a copy and check a known tag, revision and attachment. Keep the original version for recovery. To uninstall Portable, remove only the program folder after checking the backup.

[Administration](SERVER.md) · [Development](../CONTRIBUTING.md)

---

## Linux · v2027.01.02.1

**v2027.01.02.1 · Linux PC · Edge or Chrome · Training data only**

1. In a Python 3.14 environment install requirements.txt. Use `python soma_server.py ./training init` once, then `python soma_server.py ./training serve`. Open the printed URL and sign in with your personal key.
2. Check an equipment class, units, tag format and required properties for the project stage. Check range boundaries and overlaps. Submit corrections as a new revision for independent review.
3. Send the published revision to Audit. Select EDWall-3D for a model export and keep all tables together. Confirm the project and revision at the destination.

Keep original files and work in a new folder. Before installing, compare each download with SHA256SUMS.txt from the same release. If your administrator has already started the server, open the supplied address in your browser. Use your own account. The exchange checks are included.

## Первые шаги

**v2027.01.02.1 · ПК с Linux · Edge или Chrome · Учебные данные**

1. Для запуска сервера распакуйте архив, создайте среду Python 3.14 и установите зависимости командой `python -m pip install -r requirements.txt`. Для нового хранилища выполните `python soma_server.py ./training init`, затем `python soma_server.py ./training serve`. Откройте выведенный адрес. Для входа нужен персональный ключ.
2. Откройте класс оборудования. Сопоставьте его свойства, единицы измерения, маску тега и обязательность по стадии проекта. При работе с диапазонами проверьте границы и пересечения. Если диапазон отклонён, сохраните отказ и оформите новую редакцию.
3. Передайте редакцию на проверку другому сотруднику. Для Audit используйте опубликованную редакцию. При экспорте для модели выберите получателя **EDWall-3D**. Сохраните весь набор таблиц вместе и сверьте проект с получателем.
4. В отдельном приложении Portable для первой тренировки можно выбрать **Открыть пример без папки**. Этот пример не создаёт серверную учётную запись.

Сохраните оригиналы, работайте в новой папке. Если сервер уже развёрнут, откройте адрес от администратора и используйте свою учётную запись. Проверки обмена встроены. При самостоятельной установке скачайте файлы одного выпуска и проверьте их командой `sha256sum -c SHA256SUMS.txt`. Для полной проверки в каталоге должны быть все файлы из описи.

## Spatial Studio

Select a project and revision, then check the class and range in the requirements matrix. Review affected rows before publishing. Preserve the published file for the receiving team.

Выберите проект и редакцию. В матрице требований проверьте класс и диапазон. Перед публикацией просмотрите затронутые строки. Сохраните опубликованный файл для получателей.

## Releases · Выпуски

[Standard](https://github.com/Kivian-hub/EDWall-Standard/releases/tag/v2027.01.02.1) · [Audit](https://github.com/Kivian-hub/EDWall-Audit/releases/tag/v2027.01.02.1) · [3D](https://github.com/Kivian-hub/EDWall-3D/releases/tag/v2027.01.02.1) · [Handover](https://github.com/Kivian-hub/EDWall-Handover/releases/tag/v2027.01.02.1) · [Hub](https://github.com/Kivian-hub/EDWall-Hub/releases/tag/v2027.01.02.1)
