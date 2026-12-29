# Help and FAQ

[Русский](#russian) · [Quickstart](README.md#quickstart) · [Portable](#portable) · [Server](#server) · [Data and export](#data-and-export) · [Get help](#get-help)

## Portable

**Which download do I open?**

Use [Portable ZIP](https://github.com/Kivian-hub/EDWall-Standard/releases/latest/download/EDWall-Standard-Portable.zip). Extract it and double-click **EDWall-Standard Portable.html**. The two GitHub *Source code* downloads are for building the application. You only need Edge or Chrome to run the HTML.

**Can I try it without sharing a folder?**

Choose **Try a sample without a folder** on the start screen. You can check the pump tag and download the sample export. Reloading or closing the sample discards edits. To keep a project, select **Open or create a project folder** at the start and choose **Sample model** or **New model** in an empty folder.

**Why can't I choose a folder?**

Open the extracted file directly in Edge or Chrome. Firefox and Safari are unsupported. Select a new local folder you can write to and grant read and write access. If your browser or organization blocks folder access, ask the administrator about the permission. Do not put database files on a shared drive for team editing.

**How do I inspect a file or import definitions?**

Use **Open file** to inspect an exchange package. Use **Import definitions** to preview a queue of Excel or CSV inputs before applying the changes.

**Where did my changes go?**

Use **Go to unsaved attribute** to find each dot, then **Check changes** and **Save changes**. The field values live only in this session until you confirm them. Finish with **Save now** or **Check in** as appropriate. Refreshing or closing the tab can discard unconfirmed entries.

**The folder is locked or a save was interrupted. How do I recover?**

Close other tabs using the folder. Use one browser profile. Preserve a copy of the entire closed folder before retrying. Reopen it with the same HTML version. For a conflict, keep both copies and the `.tectum-portable.pending.json` file. Do not overwrite the other version. Reopen a separate known-good backup to compare revisions.

**How do I move a project?**

Close the workspace and copy the whole folder. Keep the ID-named `.soma.sqlite` files and `.tectum-portable.sqlite` together. The latter holds local workspaces and history. Moving from Desktop also requires [importing its history](docs/PORTABLE.md#move-from-desktop). Preserve the original Desktop backup for private checkouts and drafts.

## Server

**What do I do with a reference number?**

Give the number to your local operator. They can [look up the operation](docs/SERVER.md#find-a-rejected-operation-by-reference-number) on the original server even after restarting it. Keep your personal key and project files private. If there was no reply, reconnect and check the latest changes before trying again.

**Why can only the host connect?**

The ordinary `serve` command listens locally. Follow [team setup](docs/STANDARD.md#team-access) to configure HTTPS. On a colleague's computer use the server address, not `127.0.0.1`. Check the subnet, port, certificate trust and project grant. An administrator can run `check` with Server stopped.

<a id="rotate-key"></a>

**What if a user loses an access key?**

Stop Server. From the extracted directory run the following command with your data path and the existing account name. Give the new key only to that person, then restart Server. The previous key stops working.

```powershell
.\EDWall-Standard-Server.exe DATA rotate alex
```

<a id="test-backup"></a>

**How can I test a backup without replacing the original?**

Stop Server first. Use a fresh backup filename and an unused destination directory. Record the SHA-256 printed by `backup` and replace `SHA256` with it. Compare the project IDs and grants from both checks. Keep a separate backup of any reference library.

```powershell
.\EDWall-Standard-Server.exe DATA check
.\EDWall-Standard-Server.exe DATA backup backup.zip
.\EDWall-Standard-Server.exe NEW restore backup.zip SHA256
.\EDWall-Standard-Server.exe NEW check
```

## Data and export

**Why is the CFIHOS library unavailable?**

The release contains mapping definitions. The Extended reference database needs separate access rights. Follow [the Server instructions](docs/STANDARD.md#reference-library-and-backups) for an authorized copy. The sample works without it.

**Which file should I send? Why did the hash change?**

For the standard Synapse profile, send one XLSX or the complete CSV set for the same published revision. Confirm the schema with the recipient. Compare tables, keys and values when exporting again. Timestamps may change ZIP or XLSX hashes. Keep the original file and its SHA-256 if the recipient needs the exact bytes. [Export guide](docs/EXPORT.md)

## Get help

If Portable cannot open a folder, sample or EDWall reference, choose **Review details for support**. Inspect the version, reference number, time, action and reason before choosing **Save text file**. The reference number identifies this attempt in the text file. No support request is sent automatically.

Search [existing issues](https://github.com/Kivian-hub/EDWall-Standard/issues) first. Include the edition, version, browser or operating system and a short synthetic example. Remove keys, internal paths, names and project data. **Public issues are visible to everyone.**

[Ask a question](https://github.com/Kivian-hub/EDWall-Standard/issues/new?template=question.yml) · [Report a bug](https://github.com/Kivian-hub/EDWall-Standard/issues/new?template=bug_report.yml) · [Suggest a feature](https://github.com/Kivian-hub/EDWall-Standard/issues/new?template=feature_request.yml)

**Security problem?** [Send a private report](https://github.com/Kivian-hub/EDWall-Standard/security/advisories/new). See [SECURITY](SECURITY.md) for details.

<a id="russian"></a>

## Русский

[Первый запуск](README.md#russian) · [Настройка Server](docs/STANDARD.md#team-access-ru) · [Выгрузка](docs/EXPORT.md#russian) · [Задать вопрос](https://github.com/Kivian-hub/EDWall-Standard/issues/new?template=question.yml)

### Portable на одном компьютере

**Какой файл открыть?** Скачайте [основной архив](https://github.com/Kivian-hub/EDWall-Standard/releases/latest/download/EDWall-Standard-Portable.zip) и распакуйте его. Двойным щелчком откройте **EDWall-Standard Portable.html** в Edge или Chrome. Архивы *Source code* предназначены для самостоятельной сборки.

**Можно обойтись без доступа к папке?** Да. На стартовом экране выберите **Language → Русский**, затем **«Открыть пример без папки»**. Можно проверить тег насоса и скачать выгрузку. При закрытии или обновлении страницы изменения в примере пропадут. Для постоянного проекта сначала нажмите **«Открыть или создать папку проекта»**, укажите пустую папку и выберите **«Пример модели»** или **«Новая модель»**.

**Как сохранить сведения об ошибке?** Если Portable не открывает папку, пример или ссылку EDWall, нажмите **«Посмотреть сведения для поддержки»**. Проверьте версию, номер обращения, время, действие и причину. Нажмите **«Сохранить текстовый файл»**. В файле будет только показанный текст. Номер помогает различать попытки. Программа ничего не отправляет и не регистрирует заявку.

**Не открывается папка.** Используйте распакованный HTML и локальную папку с правом записи. Разрешите чтение и запись в браузере. Firefox и Safari не поддерживаются. Если выбор папки блокирует политика организации, обратитесь к администратору.

**Как посмотреть пакет или импортировать определения?** Нажмите **«Открыть файл»**, чтобы посмотреть пакет обмена. Для предварительной проверки изменений из Excel или CSV используйте **«Импорт определений»**.

**Как сохранить заполненные поля?** Нажмите **«Перейти к несохранённому атрибуту»**. Для каждого атрибута с точкой нажмите **«Проверить изменения»** и **«Сохранить изменения»**. Затем сохраните работу или примите правки. Неподтверждённые значения можно потерять при обновлении страницы или закрытии вкладки.

**Папка занята или запись прервалась.** Закройте остальные вкладки проекта. Пользуйтесь одним профилем браузера. Сохраните копию всей закрытой папки. Откройте её с той же версией HTML. При конфликте сохраните обе копии и файл `.tectum-portable.pending.json`. Для сравнения откройте отдельно копию исправной резервной версии.

**Как перенести историю?** Закройте проект и скопируйте всю папку, включая скрытый файл `.tectum-portable.sqlite`. Не переименовывайте файлы моделей. При переносе из Desktop сначала примите нужные правки и закройте Desktop. Скопируйте модели из `.local/projects` в новую папку. Откройте её в Portable, выберите импорт истории Desktop и укажите папку `.local/standard-editor` с файлом `access.sqlite`. Для личных черновиков сохраните полную резервную копию Desktop.

### Server для команды

**Кому передать номер обращения?** Сообщите номер местному оператору. Он сможет [найти операцию](docs/SERVER.md#как-найти-отказ-по-номеру-обращения) на исходном сервере даже после перезапуска. Не передавайте личный ключ и файлы проекта. Если ответа не было, восстановите соединение и проверьте последние изменения перед повтором.

**Коллеги не могут подключиться.** Для работы в сети нужен [запуск с HTTPS](docs/STANDARD.md#team-access-ru). На другом компьютере введите адрес сервера вместо `127.0.0.1`. Проверьте подсеть, порт, доверие к сертификату и права на проект. Для совместной работы используйте браузер.

**Потерян ключ доступа.** Остановите Server. В [примере команды rotate](#rotate-key) замените `DATA` на путь к данным, а `alex` на имя существующего пользователя. Передайте новый ключ только ему и запустите Server. Старый ключ перестанет действовать.

**Как проверить резервную копию?** Остановите Server. Выполните [команды резервного копирования](#test-backup) с новым именем архива. Вместо `SHA256` подставьте выведенную сумму, вместо `NEW` укажите новую папку. Сравните проекты и права в результатах обеих команд `check`. Справочник CFIHOS сохраняйте отдельно.

### Данные и помощь

**Справочник CFIHOS недоступен.** База Extended требует отдельных прав. [Подключите разрешённую копию](docs/STANDARD.md#russian) в Server. Для примера модели она не нужна.

**Как сверить повторную выгрузку?** Для одной редакции и схемы сравните таблицы, ключи и значения. Время создания ZIP или XLSX может отличаться. Если получателю нужен в точности тот же файл, сохраните исходную выгрузку и её SHA-256. [Как выбрать формат](docs/EXPORT.md#russian)

**Нужна помощь?** Проверьте [открытые обращения](https://github.com/Kivian-hub/EDWall-Standard/issues), [задайте вопрос](https://github.com/Kivian-hub/EDWall-Standard/issues/new?template=question.yml) или [сообщите об ошибке](https://github.com/Kivian-hub/EDWall-Standard/issues/new?template=bug_report.yml). Можно писать по-русски. Укажите версию и шаги на условном примере. Удалите из снимков экрана и журналов ключи, личные сведения и данные проекта. [Об уязвимости сообщите конфиденциально](SECURITY.md#russian).
