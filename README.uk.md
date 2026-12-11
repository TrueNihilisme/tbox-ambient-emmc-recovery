# Відновлення Carlinkit Tbox Ambient (SM6225, eMMC) з режиму 9008

[English](README.md) · **Українська**

Інструкція для коробки Carlinkit **CPC200-Tbox Ambient** (наклейка: CPC200-Tbox S, EAU, 8GB/128GB,
FCC ID 2BKBF-AMBIENT), яка не вмикається і на комп'ютері видна лише як
**Qualcomm HS-USB QDLoader 9008**.

Коротко, що з'ясувалось:

- **Пам'ять у коробці — eMMC 128 ГБ**, а не UFS.
- **Усі пакети від підтримки Carlinkit зроблені під UFS**, навіть ті, що в листі підписані «eMMC».
  Через QFIL як є вони не прошиваються: програмувальник пробує відкрити UFS, падає, і нічого не записується.
- **Що спрацювало:** пакет **«UHD ufs»** (`ufs.zip`, збірка від 16.12.2023, Android 13) з європейськими
  налаштуваннями модема (`fs_image.tar.gz.mbn_EU.img`). Карту запису перераховано під eMMC:
  сектор 4096 → 512 байт, усе в одну область пам'яті, адреси взято з розмітки самої коробки.
  Розділ `persist` і розмітку (GPT) залишено рідні.
- **Що не підійшло:** «LED eMMC» / «UHD eMMC» (`2025-07-09-19-57-NA.zip`, `2025-07-24-10-45-NA.zip`,
  збірка від 30.12.2024). Прошивка записувалась, але коробка нормально не завантажувалась:
  підсвітка лише рожева, Bluetooth не з'являвся.

---

## Що є в репозиторії

| Файл | Для чого |
|---|---|
| `README.md` | ця інструкція |
| `convert-ufs-to-emmc.py` | робить карту запису під eMMC з UFS-пакета Carlinkit і список для бекапу |
| `read-gpt.xml` | читає розмітку коробки (перші 34 сектори) |
| `rawprogram_emmc_eu.xml` | готова карта, з якою коробка ожила (лише для коробки з такою самою розміткою; краще зробити свою, крок 6) |

---

## 1. Що потрібно

- Комп'ютер з Windows 10/11.
- Кабель USB, яким коробка підключається до машини.
- Скріпка або голка для SIM-лотка.
- Python 3 (python.org), щоб запустити скрипт. Додаткові модулі не потрібні.
- Близько 15 ГБ вільного місця.

## 2. Що завантажити

Посилання від підтримки Carlinkit (Google Drive):

| Що | Посилання | Розмір | SHA-256 |
|---|---|---|---|
| Програма для прошивки (драйвер Qualcomm + QPST) | https://drive.google.com/file/d/1f46a31YZR8d_Kmyp3l7CWcrQXO-zCYiD | 59 968 813 байт, `Burning file tutorial.zip` | `E8C4D74BA633C8B2D2D0FB9023A5883AEF73C0243CF0E120E3E8458187BCF4F4` |
| Прошивка «UHD ufs» (та, що підійшла) | https://drive.google.com/file/d/1jj9galOFZd5F26nin2VRrWmm7nBgyVgS/view | 2 795 830 438 байт, `ufs.zip` | `44FD55ABC7CC7BF04DF83E2250ED0E9333A80DD67EE467F7E7735DC377DBE485` |

Перевірити, що файл завантажився цілим (PowerShell):

```powershell
Get-FileHash -Algorithm SHA256 .\ufs.zip
```

Розпакуйте `ufs.zip`, наприклад у `C:\tbox`. Усередині буде тека `C:\tbox\ufs` з образами
(`xbl.elf`, `boot.img`, `super_1.img` … `rawprogram0_split.xml`, `prog_firehosei_Qcm6225_ddr.elf` та інші).

## 3. Драйвер і QPST

1. Розпакуйте `Burning file tutorial.zip`. Усередині два архіви:
   `Qualcomm USB Driver.zip.zip` і `qpst.win.2.7_installer_00487.3.zip`.
2. Встановіть драйвер: `Qualcomm USB Driver.zip\setup.exe` (підписаний Qualcomm Technologies).
3. Встановіть QPST: `QPST.2.7.487.3.exe`. Він ставиться в `C:\Program Files (x86)\Qualcomm\QPST\`.
   Потрібні з нього дві програми командного рядка, `bin\QSaharaServer.exe` і `bin\fh_loader.exe`.

Далі в командах:

```bat
set QPST=C:\Program Files (x86)\Qualcomm\QPST\bin
set PKG=C:\tbox\ufs
set WORK=C:\tbox\work
mkdir %WORK%
```

## 4. Перевести коробку в режим 9008

1. Відключіть коробку від USB.
2. Вставте скріпку в отвір на корпусі і тримайте.
3. Не відпускаючи, підключіть коробку до комп'ютера, потримайте ще 2–3 секунди, відпустіть.
4. У «Диспетчері пристроїв» → «Порти (COM і LPT)» має з'явитися
   **Qualcomm HS-USB QDLoader 9008 (COMx)**. Запам'ятайте номер, далі тут `COM3`.

Якщо коробка вже не вмикається, вона може бути в 9008 і без скріпки.

## 5. Завантажити програмувальник і перевірити тип пам'яті

```bat
"%QPST%\QSaharaServer.exe" -p \\.\COM3 -s 13:%PKG%\prog_firehosei_Qcm6225_ddr.elf
```

Має закінчитись так:

```
File transferred successfully
Sahara protocol completed
```

Програмувальник працює лише в оперативній пам'яті коробки й нічого не записує. Тепер тип пам'яті:

```bat
cd /d %WORK%
"%QPST%\fh_loader.exe" --port=\\.\COM3 --memoryname=emmc --getstorageinfo=0 --noprompt --zlpawarehost=1
```

Так це виглядало на цій коробці:

```
TARGET SAID: 'INFO: Storage type set to value eMMC'
TARGET SAID: 'INFO: Device Total Logical Blocks: 0xe680000'
TARGET SAID: 'INFO: Device Block Size in Bytes: 0x200'
TARGET SAID: 'INFO: {"storage_info": {"total_blocks":241696768, "block_size":512, ... "mem_type":"eMMC","prod_name":"AKL11X"}}'
{All Finished Successfully}
```

А з `--memoryname=ufs` на цій же коробці:

```
TARGET SAID: 'ERROR: Failed to open device, type:UFS, slot:0, lun:0 error:3'
```

## 6. Бекап і карта запису

**Прочитати розмітку коробки** (скопіюйте `read-gpt.xml` у `%WORK%`):

```bat
cd /d %WORK%
"%QPST%\fh_loader.exe" --port=\\.\COM3 --memoryname=emmc --convertprogram2read --sendxml=read-gpt.xml --search_path=%WORK% --mainoutputdir=%WORK% --noprompt --zlpawarehost=1
```

З'явиться `box_gpt0.bin` (17 408 байт). На цій коробці в ньому 88 розділів, A/B-слоти, активний слот A.

**Бекап усіх розділів, крім великих** (`super`, `userdata`, `rawdump`, `logdump`, `qcache`), близько 1,4 ГБ.
Тут унікальні дані коробки (`persist`, `modemst1/2`, `fsg`, `devinfo` …), зробіть його обов'язково:

```bat
python convert-ufs-to-emmc.py backup-xml box_gpt0.bin backup.xml
mkdir backup
"%QPST%\fh_loader.exe" --port=\\.\COM3 --memoryname=emmc --convertprogram2read --sendxml=backup.xml --search_path=%WORK% --mainoutputdir=%WORK%\backup --noprompt --zlpawarehost=1
```

Файли `<розділ>.bin` з'являться в `%WORK%\backup` (на цій коробці 83 файли, 1438 МБ).

**Карта запису під eMMC:**

```bat
python convert-ufs-to-emmc.py flash-xml box_gpt0.bin %PKG% %PKG%\rawprogram_emmc_eu.xml --region EU
```

Очікуваний результат:

```
75 images, up to 6.37 GB -> C:\tbox\ufs\rawprogram_emmc_eu.xml
left as on the box: BackupGPT, PrimaryGPT, logfs, persist
```

Скрипт перевіряє, що кожен образ влазить у свій розділ коробки, і нічого не записує, якщо щось не так.
Без `--region EU` модемні налаштування (`fsg`, `modemst1/2`) лишаються ті, що є в коробці (тоді 72 образи).

## 7. Прошивка

Коробка має бути в режимі програмувальника (крок 5). Якщо після кроку 6 ви її не відключали, вона в ньому.

```bat
cd /d %PKG%
"%QPST%\fh_loader.exe" --port=\\.\COM3 --memoryname=emmc --sendxml=rawprogram_emmc_eu.xml --search_path=%PKG% --mainoutputdir=%WORK% --noprompt --zlpawarehost=1
```

`patch0.xml` з пакета **не надсилати**: він правив би розмітку під UFS.

Кінець журналу на цій коробці:

```
{All Finished Successfully}
Overall to target 160.469 seconds (39.24 MBps)
```

**Перевірка:** прочитати назад `xbl_a` і порівняти з `xbl.elf`. Рядок для `xbl_a` візьміть із
`rawprogram_emmc_eu.xml`, змініть у ньому `filename` на `rb_xbl_a.bin`, збережіть як `check.xml` у `%WORK%`, тоді:

```bat
cd /d %WORK%
"%QPST%\fh_loader.exe" --port=\\.\COM3 --memoryname=emmc --convertprogram2read --sendxml=check.xml --search_path=%WORK% --mainoutputdir=%WORK% --noprompt --zlpawarehost=1
powershell -Command "$a=[IO.File]::ReadAllBytes('%WORK%\rb_xbl_a.bin'); $b=[IO.File]::ReadAllBytes('%PKG%\xbl.elf'); if([Linq.Enumerable]::SequenceEqual([byte[]]$a[0..($b.Length-1)],$b)){'MATCH'}else{'DIFF'}"
```

## 8. Запуск і ознаки, що все вийшло

Відключіть коробку і підключіть **без скріпки**. Ознаки на цій коробці:

- уже приблизно за хвилину на телефоні в Bluetooth з'являється **«carbox»**, потім ім'я змінюється на **«Tbox Ambient»**;
- підсвітка переливається різними кольорами (з невідповідною прошивкою була лише рожева).

Меню і CarPlay перевіряються лише на магнітолі з дротовим CarPlay.

## 9. Якщо щось не так

| Що бачите | Що це і що робити |
|---|---|
| `Sahara protocol error` / `Unable to read packet header` | коробка вже в режимі програмувальника або застрягла. Якщо `fh_loader ... --nop` відповідає, просто продовжуйте з fh_loader. Якщо ні, відключіть і знову введіть у 9008 (крок 4) |
| `Failed to open device, type:UFS` | указано `--memoryname=ufs`. Для цієї коробки — лише `emmc` |
| `your target is speaking SAHARA protcol` | програмувальник упав, коробка повернулась у Sahara. Почніть знову з кроку 5 |

**Чому не QFIL як є.** Звичайний сценарій QFIL для цих пакетів (Flat Build, `rawprogram0_split.xml` + `patch0.xml`,
тип пам'яті UFS) на цій коробці впав на першому ж образі. Першим у черзі був `persist.img`, тобто QFIL
перезаписав би унікальні дані коробки. У QFIL можна вибрати тип eMMC і підкласти `rawprogram_emmc_eu.xml`
без `patch0.xml`, але цей шлях на коробці не перевірявся. Перевірений шлях — команди вище.

## 10. Повернення з бекапу

Список бекапу (`backup.xml`) годиться і для запису назад: той самий файл, але **без** `--convertprogram2read`,
з `--search_path` на теку з бекапом. Записуйте лише ті розділи, які треба повернути: приберіть зайві
рядки з копії `backup.xml`. Цей шлях на коробці не перевірявся, програми ті самі, що в кроці 7.

---

Використано QSaharaServer і fh_loader з QPST 2.7.487.3 (Qualcomm) та драйвер Qualcomm USB Drivers for Windows 1.00.61 — обидва з архіву підтримки Carlinkit. Прошивки належать Carlinkit і в репозиторії не зберігаються, лише посилання на них.

## Підтримати

Якщо інструкція допомогла, можна підтримати автора криптодонатом:

| Мережа | Адреса |
|---|---|
| Bitcoin (BTC) | `bc1q0sw0w9mqtghrxfyyqw834sjs7t7rr7futulgv4` |
| Ethereum (ETH) | `0xAb3a04a4b52547a7f8B00abb0088D3d9d11CA461` |
| Solana (SOL) | `2QBoKrUaiAcAKxNJ7o9oe9Q16ptjLQohR8KyPX2tpJhZ` |

Надсилай кожну монету лише в мережі зі свого рядка: переказ в іншій мережі повернути неможливо.

## Ліцензія

MIT — див. [LICENSE](LICENSE). Використовуєте на власний ризик: перед записом обов'язково зробіть бекап (крок 6).
