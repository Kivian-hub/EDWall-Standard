# What is available in EDWall Standard

[Download and open the example](../README.md) · [Windows Server](STANDARD.md) · [Changes](../CHANGELOG.md)

The Portable application works in Edge or Chrome. Try the temporary example or choose a writable project folder to keep your edits. The Server edition is for shared work and independent review. Existing Desktop installations have [separate instructions](DESKTOP.md).

## Local development build

[Named RDL changes](acceptance/ST-AC17.md) describes project-bound calculation, a replacement proposal linked to a returned record, independent rechecks and the approved E02 issue in Standard Server.

[Contract reviews and training returns](acceptance/ST-EPC.md) covers the named Server review of E24, the applicable contract conditions and the price-free DEV-04 response for one assigned order line.

[Scoped access and project rule checks](acceptance/ST-EWMOD.md) documents the controlled Server issue, the offline preview, independent draft copies and the verification limits of the local training build. Public downloads have their own version history.

## Exchange

| Route | Scope |
| --- | --- |
| CSV → Basic format | Export a ZIP with separate tables. Check the receiving system after import. |
| XLSX → Basic format | Export a workbook with the same tables. Verify identifiers, units and references. |
| CSV → SQL | A separate integration exercise. Database deployment is outside the current distribution. |
| XLSX → SQL | A separate integration exercise with the same limits. |

For the model viewer select EDWall-3D and check the inventory before sending. See [exchange formats](EXPORT.md) for schema versions, rule limits and compatibility. CFIHOS Extended requires an independently obtained copy.

## Русский

Для знакомства откройте временный пример в [Portable](../README.md#russian). Для сохранения изменений выберите папку проекта. Для совместной работы и отдельного согласования используйте [Server](STANDARD.md). Базовый формат 1.0.0 доступен в CSV и XLSX. Загрузка в SQL остаётся отдельной проверкой интеграции. После импорта сверяйте результат в системе получателя.
