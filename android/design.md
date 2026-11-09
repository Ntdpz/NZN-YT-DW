# Design — YT-DW Android

Locked native Android design system. Applies to every Compose destination.

## Genre and structure
Modern minimal; native task workspace. Add-link form, independent scrollable queue,
and separate tools/about destination. Bottom navigation on phones, rail on tablets.
No landing-page hero, decorative graphics, fake device frames or log dump on home.

## Theme
Adapted Hum palette; retain deep blue anchor #264A61, shift cream to near-white
#F6F7F9. White surface #FFFFFF, ink #182733, muted #526371, rule #DCE3E8,
soft blue #E6EEF4, error #A52B30, error surface #FCECED, success #226844.
Named Kotlin tokens are the platform export in ui/AppTheme.kt. No per-screen hex.

## Type and space
Android SansSerif with native Thai fallback; no remote fonts. Title 26sp/600,
body 18sp, secondary 16sp, navigation 14sp. Honor full system font scaling.
4dp scale: 4/8/12/16/24/32. Controls minimum 56dp, icon targets minimum 48dp.
Rounded controls 16dp; compact sheet/card corners 20dp. Native touch feedback,
visible keyboard focus outlines; no decorative motion or automatic animation.

## Voice and states
Thai action labels: วางลิงก์, เพิ่มลงคิว, เริ่มโหลด, ยกเลิก, ลองใหม่.
Selected format uses icon, label, fill and check; status uses text as well as color.
No invented metadata, progress percent, transfer speed or thumbnails. Show real
job phase; pending quality and output destination remain properties of each job.
Add does not initiate network. Permission prompt follows explicit start action.
Reading clipboard occurs only on the explicit paste button. Completed files remain.

## About / prototype
รุ่นทดลอง badge opens full release caveat and local/network disclosure. Keep all
probe actions under tools, unavailable during queued engine work. Full details and
logs expandable. Do not hide security failures or remove engine/release gates.

## Responsive verification
Verify native dp widths 320/375/414/768 with font scales 1/2, keyboard, modal sheet,
empty/queued/error/completed states. Large text may scroll; actions and navigation
remain reachable. Do not shrink user font size to make screenshots fit.
