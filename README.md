# Anime Widget pentru Windows 11

<img src="docs/screenshot.png" alt="Anime Widget pe desktop" width="340" align="right">

Un widget mic, întunecat și semi-transparent, pe care îl ții în colțul din stânga-jos al
desktopului, deasupra zonei de vreme din taskbar. Arată anime-urile din **Watching** și
**Plan to Watch** de pe MyAnimeList care urmează să apară sau au episoade noi, cu
countdown. Pe lângă asta îți trimite **notificări native Windows** pentru:

- **episod nou** dintr-un anime din Watching, chiar la ora difuzării;
- **premieră**: primul episod dintr-un anime din Watching / Plan to Watch;
- **sezon nou anunțat** (sequel) pentru orice anime din lista ta (Watching, Plan to Watch,
  Completed, On-Hold), inclusiv lanțuri de tipul S1 → S2 → S3;
- **premiera sezonului nou**.

Nu ai nevoie de cont de dezvoltator, cheie API sau parolă. Ajunge username-ul de MAL,
iar lista trebuie să fie publică (setarea implicită pe MAL).

## Cum funcționează

| Ce | De unde |
|---|---|
| Lista ta (status, episoade văzute) | lista publică de pe `myanimelist.net` |
| Ora exactă a episoadelor, sezoane noi, coperți | API-ul public AniList (fiecare anime e legat de ID-ul MAL) |
| Notificări | Windows toast (WinRT), prin PowerShell-ul inclus în Windows |

Verificarea completă rulează la fiecare **60 de minute** (se poate schimba). Notificările
pentru episoade vin **la minut**, pentru că widgetul cunoaște dinainte ora difuzării și nu
așteaptă următoarea verificare.

## Instalare (o singură dată)

1. Descarcă proiectul: butonul verde **Code → Download ZIP** de pe GitHub, apoi
   dezarhivează-l unde vrei, de exemplu în Documente. Merge și cu
   `git clone`.
2. Dă dublu-click pe **`install.bat`**. Scriptul:
   - verifică dacă ai Python. Dacă nu, îl instalează cu `winget` (Python 3.12 de pe
     python.org, doar pentru utilizatorul tău, fără drepturi de administrator), după ce te
     întreabă;
   - instalează Pillow (pentru coperți) și PyInstaller într-un mediu separat (`.venv`);
   - construiește **`AnimeWidget.exe`** și îl copiază în
     `%LOCALAPPDATA%\Programs\AnimeWidget`;
   - pune o scurtătură „Anime Widget” în meniul Start și pornește widgetul.
3. La prima pornire se deschide fereastra **„Conectează-ți lista de anime”**:
   - Platformă: **MyAnimeList**
   - Username: numele tău de pe MAL
   - Lasă bifat **„Pornește automat cu Windows”** dacă vrei să pornească singur
   - Apasă **Salvează**. Primești o notificare „Anime Widget e activ”.

## Pornire automată cu Windows

Ai trei variante, alege una:

**A. Din widget (cea mai simplă).** Click dreapta pe widget → bifează **„Pornește cu
Windows”**. Asta scrie `AnimeWidget.exe` în
`HKCU\Software\Microsoft\Windows\CurrentVersion\Run`, adică lista de programe de pornire a
utilizatorului tău. Nu cere drepturi de administrator. Ca să oprești pornirea automată,
debifezi aceeași opțiune.

**B. Din folderul Startup (manual).**
1. Apasă `Win + R`, scrie `shell:startup` și apasă Enter. Se deschide folderul Startup.
2. Într-o altă fereastră deschide `%LOCALAPPDATA%\Programs\AnimeWidget`.
3. Click dreapta pe `AnimeWidget.exe` → **Show more options** → **Create shortcut**, apoi
   mută scurtătura în folderul Startup.

Folosește doar una dintre variantele A și B. Și dacă le pornești pe amândouă, rulează o
singură instanță.

**Verificare.** Deschide Task Manager (`Ctrl + Shift + Esc`) → **Startup apps**. Acolo
trebuie să apară „AnimeWidget” cu Enabled. Tot de acolo îl poți dezactiva.

## Folosire

- **Click pe un anime**: se deschide pagina lui pe MyAnimeList.
- **Trage de antet** (zona cu „Anime”) ca să muți widgetul. Poziția se păstrează.
  Click dreapta → „Resetează poziția” îl aduce înapoi în stânga-jos.
- **Click dreapta oriunde**: meniul cu Reîmprospătează, Setări cont, Pornește cu Windows,
  Notificări pornit/oprit, Notificare de test și Ieșire.
- Widgetul stă **sub toate ferestrele**, ca un element al desktopului. Îl vezi cu `Win + D`.
- Bara colorată din stânga fiecărui rând: **albastru** = Watching, **gri** = Plan to Watch,
  **portocaliu** = sezon nou anunțat (nu e încă în lista ta).
- **„+3 noi”** în dreapta unui rând înseamnă că au apărut 3 episoade pe care nu le-ai bifat
  ca văzute pe MAL.

## Opțiuni avansate (`config.json`)

Click dreapta → „Opțiuni avansate (config.json)…” deschide fișierul în Notepad. Salvează, iar
widgetul aplică singur modificările.

| Cheie | Implicit | Ce face |
|---|---|---|
| `refresh_minutes` | `60` | cât de des verifică listele (minim 15) |
| `max_items` | `6` | câte rânduri arată |
| `title_language` | `"romaji"` | `"romaji"`, `"english"` sau `"native"` |
| `opacity` | `0.92` | transparența (0.3 – 1.0) |
| `width` | `340` | lățimea în pixeli (la 100% scalare) |
| `show_covers` | `true` | coperțile mici |
| `show_sequels` | `true` | arată și sezoanele noi care nu sunt încă în lista ta |
| `notify_every_episode` | `true` | notificare la fiecare episod nou din Watching |
| `notify_premieres` | `true` | notificare la primul episod |
| `notify_sequels` | `true` | notificare la anunțarea unui sezon nou |
| `sequel_formats` | `["TV","TV_SHORT","ONA","MOVIE"]` | ce tipuri de continuări contează (poți adăuga `"OVA"`, `"SPECIAL"`) |
| `mal_client_id` | `""` | doar dacă lista ta MAL e privată (vezi mai jos) |

Datele stau în `%APPDATA%\AnimeWidget`: `config.json`, `state.json` (ce ți s-a notificat deja),
`covers\` și `widget.log` pentru depanare.

### Dacă lista ta MAL e privată

Varianta cea mai simplă: pe MAL → Settings → **List** → fă lista publică. Altfel, poți
folosi API-ul oficial MAL:
1. Intră pe <https://myanimelist.net/apiconfig> → **Create ID**.
2. App Type: `other`, App Redirect URL: `http://localhost`, restul cum vrei.
3. Copiază **Client ID** în Setări cont → „MAL Client ID”.

## Rulare direct din cod (fără .exe)

```powershell
.\.venv\Scripts\pythonw.exe anime_widget.py
```

`pythonw` rulează fără fereastră de consolă. Fără Pillow merge tot, doar fără coperți.

## Dezinstalare

Click dreapta → Ieșire, apoi dublu-click pe `uninstall.bat`. Scriptul șterge exe-ul,
pornirea automată și scurtătura din Start. La final te întreabă dacă șterge și setările.

## Probleme frecvente

- **Nu apar notificări**: Settings → System → Notifications → verifică să fie pornite și ca
  „Do not disturb” să fie oprit. Click dreapta pe widget → „Trimite o notificare de test”.
- **„Utilizator MAL inexistent sau listă privată”**: verifică username-ul, exact cum apare
  în URL-ul profilului (`myanimelist.net/profile/<username>`), și dacă lista e publică.
- **Windows Defender / SmartScreen avertizează la exe**: e normal pentru exe-uri construite
  local cu PyInstaller, care nu sunt semnate. Exe-ul e construit din codul din folder pe
  propriul PC.
- **Prima verificare durează ~20–60 s** la liste mari, pentru că AniList permite 30 de
  cereri pe minut. După aceea totul rulează în fundal.
