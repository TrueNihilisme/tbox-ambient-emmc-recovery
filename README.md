# Carlinkit Tbox Ambient (SM6225, eMMC) unbrick from EDL / 9008

**English** · [Українська](README.uk.md)

How to bring back a Carlinkit **CPC200-Tbox Ambient** (sticker: CPC200-Tbox S, EAU, 8GB/128GB,
FCC ID 2BKBF-AMBIENT) that no longer boots and shows up on a PC only as
**Qualcomm HS-USB QDLoader 9008**, plus a small tool that makes Carlinkit's QFIL packages usable on it.

## The short version

- **The box has eMMC (128 GB), not UFS.**
- **Every recovery package Carlinkit support hands out is built for UFS**, including the ones labelled "eMMC".
  Flashed with QFIL as-is they fail right away: the firehose programmer tries to open UFS, gives up, and nothing is written.
- **What worked:** the **"UHD ufs"** package (`ufs.zip`, build of 2023-12-16, Android 13) with the European
  modem configuration (`fs_image.tar.gz.mbn_EU.img`), written with a layout converted for eMMC:
  4096-byte sectors become 512-byte sectors, everything goes to the single eMMC user area, and every image
  lands in the partition of the same name in the box's own GPT. `persist` and the GPT itself are left untouched.
- **What did not work:** the "LED eMMC" / "UHD eMMC" packages (`2025-07-09-19-57-NA.zip`, `2025-07-24-10-45-NA.zip`,
  build of 2024-12-30). They flash, but the box never finishes booting: the light strip stays pink and no Bluetooth shows up.

## What is in this repository

| File | Purpose |
|---|---|
| `convert-ufs-to-emmc.py` | builds an eMMC flash list from a Carlinkit UFS package, and a backup read list |
| `read-gpt.xml` | reads the box's partition table (first 34 sectors) |
| `rawprogram_emmc_eu.xml` | the flash list that revived the box (only valid for an identical layout; better build your own, step 6) |

## 1. You need

- A Windows 10/11 PC.
- The USB cable the box normally uses in the car.
- A paper clip or SIM-eject pin.
- Python 3 (python.org) for the script, no extra modules.
- About 15 GB of free disk space.

## 2. Downloads

Links from Carlinkit support (Google Drive):

| What | Link | Size | SHA-256 |
|---|---|---|---|
| Flash tool (Qualcomm driver + QPST) | https://drive.google.com/file/d/1f46a31YZR8d_Kmyp3l7CWcrQXO-zCYiD | 59 968 813 bytes, `Burning file tutorial.zip` | `E8C4D74BA633C8B2D2D0FB9023A5883AEF73C0243CF0E120E3E8458187BCF4F4` |
| Firmware "UHD ufs" (the one that worked) | https://drive.google.com/file/d/1jj9galOFZd5F26nin2VRrWmm7nBgyVgS/view | 2 795 830 438 bytes, `ufs.zip` | `44FD55ABC7CC7BF04DF83E2250ED0E9333A80DD67EE467F7E7735DC377DBE485` |

Check the download (PowerShell):

```powershell
Get-FileHash -Algorithm SHA256 .\ufs.zip
```

Unpack `ufs.zip`, for example to `C:\tbox`. You get `C:\tbox\ufs` with the images
(`xbl.elf`, `boot.img`, `super_1.img` … `rawprogram0_split.xml`, `prog_firehosei_Qcm6225_ddr.elf` and so on).

## 3. Driver and QPST

1. Unpack `Burning file tutorial.zip`. Inside are `Qualcomm USB Driver.zip.zip` and `qpst.win.2.7_installer_00487.3.zip`.
2. Install the driver: `Qualcomm USB Driver.zip\setup.exe` (signed by Qualcomm Technologies).
3. Install QPST: `QPST.2.7.487.3.exe`. It goes to `C:\Program Files (x86)\Qualcomm\QPST\`.
   Two command-line tools from it are used: `bin\QSaharaServer.exe` and `bin\fh_loader.exe`.

The commands below use:

```bat
set QPST=C:\Program Files (x86)\Qualcomm\QPST\bin
set PKG=C:\tbox\ufs
set WORK=C:\tbox\work
mkdir %WORK%
```

## 4. Put the box into 9008 mode

1. Unplug the box.
2. Push the paper clip into the pin hole and keep it pressed.
3. While holding it, plug the box into the PC, wait 2–3 seconds, release.
4. Device Manager → Ports (COM & LPT) shows **Qualcomm HS-USB QDLoader 9008 (COMx)**. Note the number; `COM3` below.

A box that does not boot at all may already be in 9008 without the pin.

## 5. Load the programmer and check the storage type

```bat
"%QPST%\QSaharaServer.exe" -p \\.\COM3 -s 13:%PKG%\prog_firehosei_Qcm6225_ddr.elf
```

It should end with:

```
File transferred successfully
Sahara protocol completed
```

The programmer runs from the box's RAM and writes nothing. Now the storage type:

```bat
cd /d %WORK%
"%QPST%\fh_loader.exe" --port=\\.\COM3 --memoryname=emmc --getstorageinfo=0 --noprompt --zlpawarehost=1
```

On the box this was written for:

```
TARGET SAID: 'INFO: Storage type set to value eMMC'
TARGET SAID: 'INFO: Device Total Logical Blocks: 0xe680000'
TARGET SAID: 'INFO: Device Block Size in Bytes: 0x200'
TARGET SAID: 'INFO: {"storage_info": {"total_blocks":241696768, "block_size":512, ... "mem_type":"eMMC","prod_name":"AKL11X"}}'
{All Finished Successfully}
```

With `--memoryname=ufs` the same box answers:

```
TARGET SAID: 'ERROR: Failed to open device, type:UFS, slot:0, lun:0 error:3'
```

## 6. Backup and flash list

**Read the partition table** (copy `read-gpt.xml` to `%WORK%`):

```bat
cd /d %WORK%
"%QPST%\fh_loader.exe" --port=\\.\COM3 --memoryname=emmc --convertprogram2read --sendxml=read-gpt.xml --search_path=%WORK% --mainoutputdir=%WORK% --noprompt --zlpawarehost=1
```

This produces `box_gpt0.bin` (17 408 bytes). On this model it lists 88 partitions with A/B slots.

**Back up every partition except the big ones** (`super`, `userdata`, `rawdump`, `logdump`, `qcache`), about 1.4 GB.
This is where the box's unique data lives (`persist`, `modemst1/2`, `fsg`, `devinfo` …). Do not skip it:

```bat
python convert-ufs-to-emmc.py backup-xml box_gpt0.bin backup.xml
mkdir backup
"%QPST%\fh_loader.exe" --port=\\.\COM3 --memoryname=emmc --convertprogram2read --sendxml=backup.xml --search_path=%WORK% --mainoutputdir=%WORK%\backup --noprompt --zlpawarehost=1
```

**Build the eMMC flash list:**

```bat
python convert-ufs-to-emmc.py flash-xml box_gpt0.bin %PKG% %PKG%\rawprogram_emmc_eu.xml --region EU
```

Expected:

```
75 images, up to 6.37 GB -> C:\tbox\ufs\rawprogram_emmc_eu.xml
left as on the box: BackupGPT, PrimaryGPT, logfs, persist
```

The script checks that every image fits its partition on the box and writes nothing if anything is off.
Without `--region EU` the modem data partitions (`fsg`, `modemst1/2`) keep what is on the box (72 images).

## 7. Flash

The box must be running the programmer (step 5). If you did not unplug it after step 6, it still is.

```bat
cd /d %PKG%
"%QPST%\fh_loader.exe" --port=\\.\COM3 --memoryname=emmc --sendxml=rawprogram_emmc_eu.xml --search_path=%PKG% --mainoutputdir=%WORK% --noprompt --zlpawarehost=1
```

**Do not send `patch0.xml`** from the package: it would patch the partition table for UFS.

End of the log:

```
{All Finished Successfully}
Overall to target 160.469 seconds (39.24 MBps)
```

**Verify:** read `xbl_a` back and compare it with `xbl.elf`. Copy the `xbl_a` line from `rawprogram_emmc_eu.xml`,
change its `filename` to `rb_xbl_a.bin`, save it as `check.xml` in `%WORK%`, then:

```bat
cd /d %WORK%
"%QPST%\fh_loader.exe" --port=\\.\COM3 --memoryname=emmc --convertprogram2read --sendxml=check.xml --search_path=%WORK% --mainoutputdir=%WORK% --noprompt --zlpawarehost=1
powershell -Command "$a=[IO.File]::ReadAllBytes('%WORK%\rb_xbl_a.bin'); $b=[IO.File]::ReadAllBytes('%PKG%\xbl.elf'); if([Linq.Enumerable]::SequenceEqual([byte[]]$a[0..($b.Length-1)],$b)){'MATCH'}else{'DIFF'}"
```

## 8. Boot and signs of success

Unplug the box and plug it in again **without** the pin. On this box:

- after about a minute a phone sees a Bluetooth device **"carbox"**, which then renames itself to **"Tbox Ambient"**;
- the light strip cycles through colours (with the wrong firmware it stayed pink).

The menu and CarPlay itself can only be checked on a head unit with wired CarPlay.

## 9. Troubleshooting

| You see | Meaning and fix |
|---|---|
| `Sahara protocol error` / `Unable to read packet header` | the box is already running the programmer, or is stuck. If `fh_loader ... --nop` answers, carry on with fh_loader. If not, unplug and enter 9008 again (step 4) |
| `Failed to open device, type:UFS` | `--memoryname=ufs` was used. This box needs `emmc` |
| `your target is speaking SAHARA protcol` | the programmer crashed and the box fell back to Sahara. Start again from step 5 |

**Why not plain QFIL.** The usual QFIL route for these packages (Flat Build, `rawprogram0_split.xml` + `patch0.xml`,
storage UFS) failed on the very first image on this box. That first image was `persist.img`, so QFIL would have
overwritten the box's unique data. QFIL can be set to eMMC and fed `rawprogram_emmc_eu.xml` without `patch0.xml`,
but that route has not been tried on the box. The tested route is the commands above.

## 10. Restoring from the backup

The backup list (`backup.xml`) also works for writing back: the same file **without** `--convertprogram2read`,
with `--search_path` pointing at the backup folder. Write back only what you need: delete the other lines from a copy
of `backup.xml`. This direction has not been tried on the box; the tools are the same as in step 7.

---

Uses QSaharaServer and fh_loader from QPST 2.7.487.3 (Qualcomm) and the Qualcomm USB Drivers for Windows 1.00.61,
both from Carlinkit's support archive. The firmware belongs to Carlinkit and is not stored here, only linked.

## Support

If this project is useful to you, you can support its development with a crypto donation:

| Network | Address |
|---|---|
| Bitcoin (BTC) | `bc1q0sw0w9mqtghrxfyyqw834sjs7t7rr7futulgv4` |
| Ethereum (ETH) | `0xAb3a04a4b52547a7f8B00abb0088D3d9d11CA461` |
| Solana (SOL) | `2QBoKrUaiAcAKxNJ7o9oe9Q16ptjLQohR8KyPX2tpJhZ` |

Send each coin only on the network named in its row: a transfer made on another network cannot be recovered.

## License

MIT — see [LICENSE](LICENSE). Use at your own risk and always make the backup in step 6 before writing anything.
