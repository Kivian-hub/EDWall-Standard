# Tectum Standard 1.3.0-rc.3 · Release candidate / Кандидат на выпуск

## English

Check the file with Get-FileHash -Algorithm SHA256 against SHA256SUMS.txt. For Desktop or Server, extract the entire ZIP to a new writable directory on Windows x64. VERSION.txt identifies the source commit. The no-rdl builds omit CFIHOS Extended data and class translations.

Desktop and Server require the Microsoft Visual C++ v14 Redistributable for x64. Install the current supported version directly from Microsoft before launching them. On an offline computer, transfer that installer separately from a connected computer. Windows supplies the Universal CRT. [Microsoft Visual C++ Redistributable](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist/)

The original application code is under Apache-2.0. Consult LICENSE, NOTICE and the edition's third-party notices. Portable shows its notices and upstream source information under **Licenses and source code**.

Portable — double-click Tectum Standard Portable.html in Microsoft Edge. Choose Open or create a project folder, grant write access, then choose New model in an empty folder. Use one browser profile at a time. The same local operator reviews and approves revisions. Close the folder before copying it. Back up the complete folder, including .tectum-portable.sqlite (drafts and history) and any pending recovery file. For rollback open a copy of that backup with the matching HTML. To transfer a committed model to Desktop, copy its ID-named .soma.sqlite file into the closed Desktop projects directory. If a save conflicts, keep both copies and restore the original checkout base before checking in.

Desktop — run Soma.exe. Projects live under .local/projects beside the executable. Close other copies before copying a test project there. Choose Full editor or Viewer for the browser workspace. A local Chrome or Edge installation is required. Use Settings for Russian. Restart the native window after changing language.

Server — in PowerShell run the commands below from the extracted directory. Replace DATA with a new local directory. Keep the issued key private. Paste it into the sign-in page at the loopback URL. Stop the server before administration or backup.

    .\SomaServer.exe DATA init
    .\SomaServer.exe DATA issue engineer
    .\SomaServer.exe DATA role engineer Creator
    .\SomaServer.exe DATA serve

To use CFIHOS, obtain the Extended 2.0.0 source files separately under their applicable terms. In a separate source checkout use the existing offline `python -B tools/import_cfihos.py` workflow in `docs/LIBRARY.md`. With the application stopped, place the resulting verified `cfihos-2.0.0.sqlite` in `.local/library` beside Soma.exe or SomaServer.exe, then restart. Keep the library separately when backing up or moving a Server installation. The standalone candidate keeps project and file imports available without CFIHOS.

Use Relationships to explore the selected class. Reference data → Measure units → Convert a value shows an exact preview. This does not change stored values. Only compatible catalogue units can be converted. Use Export → Check inventory for a published revision. For Synapse choose plain CSV or XLSX. The additional Standard 3.0 ZIP includes unit tables for local checks. Do not submit the whole ZIP to Synapse.

Rollback — keep the original binaries and data separate. Before changes run SomaServer.exe DATA backup backup.zip and record the printed SHA-256. Restore with SomaServer.exe NEW restore backup.zip SHA256 into a new directory, then run SomaServer.exe NEW check. For Desktop preserve the closed .local folder with its matching version and reopen that copy.

## Русский

Сверьте SHA-256 файла с SHA256SUMS.txt командой Get-FileHash -Algorithm SHA256. Для Desktop или Server распакуйте весь ZIP в новую локальную папку Windows x64 с правом записи. Версия и коммит указаны в VERSION.txt. Варианты no-rdl поставляются без справочника CFIHOS Extended и переводов его классов.

Desktop и Server требуют Microsoft Visual C++ Redistributable v14 для x64. Установите актуальную поддерживаемую версию от Microsoft. Для компьютера без сети перенесите установщик отдельно. Universal CRT входит в Windows. [Microsoft Visual C++ Redistributable](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist/)

Оригинальный код приложения распространяется по Apache-2.0. Условия указаны в LICENSE, NOTICE и уведомлениях для соответствующей редакции. В Portable сведения об исходниках и лицензиях доступны в пункте «Лицензии и исходный код».

Portable — откройте Tectum Standard Portable.html двойным щелчком в Microsoft Edge. Выберите русский язык, откройте папку проекта и разрешите запись. В пустой папке нажмите «Новая модель». Работайте с папкой в одном профиле браузера. Проверку и утверждение выполняет тот же локальный пользователь. Перед копированием закройте папку. Сохраняйте её целиком, включая .tectum-portable.sqlite с черновиками и историей и файл незавершённой записи, если он есть. Для отката откройте копию резервной папки в соответствующей версии HTML. Для передачи сохранённой модели в Desktop скопируйте файл .soma.sqlite с исходным именем в папку проектов при закрытом Desktop. При конфликте сохраните обе копии и восстановите исходную модель перед сдачей правок.

Desktop — запустите Soma.exe. Проекты находятся в .local/projects рядом с программой. Копируйте тестовый проект при закрытом приложении. Полный редактор и просмотр открываются в локальном Chrome или Edge. Выберите русский в Settings и перезапустите окно Desktop.

Server — выполните команды выше в PowerShell из папки программы. Вместо DATA укажите новую локальную папку. Сохраните ключ в тайне и введите его на странице по локальному адресу из консоли. Перед администрированием и резервным копированием остановите сервер.

Для работы с CFIHOS получите исходные файлы Extended 2.0.0 отдельно на применимых условиях. Создайте базу офлайн в отдельной исходной копии командой `python -B tools/import_cfihos.py` по инструкции `docs/LIBRARY.md`. При закрытой программе поместите проверенный результат `cfihos-2.0.0.sqlite` в `.local/library` рядом с Soma.exe или SomaServer.exe и перезапустите приложение. При резервном копировании и переносе Server сохраняйте библиотеку отдельно. Импорт проектов и файлов обмена доступен без CFIHOS.

Откройте связи выбранного класса. В справочниках единиц выберите «Пересчитать значение». Предпросмотр показывает точный пересчёт совместимых величин без изменения исходных данных. Для опубликованной редакции проверьте состав экспорта. Выбирайте обычный CSV или XLSX для Synapse. Дополнительный ZIP версии 3.0 с таблицами единиц предназначен для локальной сверки.

Возврат — сохраните прежнюю программу и её данные отдельно. Для Server до изменений выполните SomaServer.exe DATA backup backup.zip и запишите SHA-256. Восстановите в новую папку командой SomaServer.exe NEW restore backup.zip SHA256 и проверьте через SomaServer.exe NEW check. Для Desktop сохраните .local при закрытой программе и откройте эту копию в соответствующей версии.
