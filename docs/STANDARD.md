# Tectum Standard 1.3.0-rc.1 · local trial / локальная проверка

## English

Verify the ZIP against SHA256SUMS.txt. Extract to a new writable directory on local Windows x64. Keep the entire directory together. VERSION.txt pins the source commit. These local copies contain CFIHOS Extended 2.0.0. Do not redistribute.

Desktop — run Soma.exe. Projects live under .local/projects beside the executable. Close other copies before copying a test project there. Choose Full editor or Viewer for the browser workspace. A local Chrome or Edge installation is required. Use Settings for Russian. Restart the native window after changing language.

Server — in PowerShell run the commands below from the extracted directory. Replace DATA with a new local directory. Keep the issued key private. Paste it into the sign-in page at the loopback URL. Stop the server before administration or backup.

    .\SomaServer.exe DATA init
    .\SomaServer.exe DATA issue engineer
    .\SomaServer.exe DATA role engineer Creator
    .\SomaServer.exe DATA serve

Use Relationships to explore the selected class. Reference data → Measure units → Convert a value shows an exact preview. This does not change stored values. Only compatible catalogue units can be converted. Use Export → Check inventory for a published revision. For Synapse choose plain CSV or XLSX. The additional Standard 3.0 ZIP includes unit tables for local checks. Do not submit the whole ZIP to Synapse.

Rollback — keep the original binaries and data separate. Before changes run SomaServer.exe DATA backup backup.zip and record the printed SHA-256. Restore with SomaServer.exe NEW restore backup.zip SHA256 into a new directory, then run SomaServer.exe NEW check. For Desktop preserve the closed .local folder with its matching version and reopen that copy.

## Русский

Сверьте SHA-256 архива с SHA256SUMS.txt. Распакуйте целиком в новую локальную папку Windows x64 с правом записи. Версия и коммит указаны в VERSION.txt. В сборку включена CFIHOS Extended 2.0.0 только для локальных испытаний. Распространение не предусмотрено.

Desktop — запустите Soma.exe. Проекты находятся в .local/projects рядом с программой. Копируйте тестовый проект при закрытом приложении. Полный редактор и просмотр открываются в локальном Chrome или Edge. Выберите русский в Settings и перезапустите окно Desktop.

Server — выполните команды выше в PowerShell из папки программы. Вместо DATA укажите новую локальную папку. Сохраните ключ в тайне и введите его на странице по локальному адресу из консоли. Перед администрированием и резервным копированием остановите сервер.

Откройте связи выбранного класса. В справочниках единиц выберите «Пересчитать значение». Предпросмотр показывает точный пересчёт совместимых величин без изменения исходных данных. Для опубликованной редакции проверьте состав экспорта. Выбирайте обычный CSV или XLSX для Synapse. Дополнительный ZIP версии 3.0 с таблицами единиц предназначен для локальной сверки.

Возврат — сохраните прежнюю программу и её данные отдельно. Для Server до изменений выполните SomaServer.exe DATA backup backup.zip и запишите SHA-256. Восстановите в новую папку командой SomaServer.exe NEW restore backup.zip SHA256 и проверьте через SomaServer.exe NEW check. Для Desktop сохраните .local при закрытой программе и откройте эту копию в соответствующей версии.
