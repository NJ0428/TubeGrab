"""
Minimal i18n module for TubeGrab.

Usage::

    from app.utils.i18n import tr, set_language, get_language

    set_language("ko")
    print(tr("Settings"))   # → "설정"
    print(tr("Settings"))   # → "Settings"  (falls back to key)
"""

from __future__ import annotations

_LANG: str = "en"

# ---------------------------------------------------------------------------
# Korean translations  (key = English source string)
# ---------------------------------------------------------------------------
_KO: dict[str, str] = {
    # ── Top bar ────────────────────────────────────────────────────────────
    "🕐 History": "🕐 기록",
    "⊞ Batch": "⊞ 일괄",
    "⊟ Pre-Queue": "⊟ 사전 큐",
    "Pre-load URLs with metadata preview": "메타데이터 미리보기로 URL 사전 적재",
    "⊟ Mini": "⊟ 미니",
    "☀ Light": "☀ 라이트",
    "☾ Dark": "☾ 다크",
    "ℹ About": "ℹ 정보",
    "⚙ Settings": "⚙ 설정",

    # ── Main window sections / labels ──────────────────────────────────────
    "VIDEO URL": "비디오 URL",
    "DOWNLOAD OPTIONS": "다운로드 옵션",
    "DOWNLOADS": "다운로드 목록",
    "Resolution:": "해상도:",
    "Format:": "형식:",
    "Quality:": "품질:",
    "Subtitles:": "자막:",
    "Save to:": "저장 위치:",
    "None": "없음",
    "Configure…": "설정…",
    "Browse…": "찾아보기…",
    "⬇  Download": "⬇  다운로드",
    "Clear Completed": "완료 항목 지우기",
    "No downloads yet. Paste a URL above to get started.":
        "다운로드가 없습니다. 위에 URL을 붙여넣어 시작하세요.",
    "View download history": "다운로드 기록 보기",
    "Add multiple URLs at once": "여러 URL을 한 번에 추가",
    "Switch to mini player mode": "미니 플레이어 모드로 전환",
    "Always on top": "항상 위",
    "Return to main window": "메인 창으로 돌아가기",
    "Close mini player": "미니 플레이어 닫기",
    "No active downloads": "활성 다운로드 없음",
    "Toggle light / dark theme": "라이트/다크 테마 전환",
    "About TubeGrab": "TubeGrab 정보",
    "Open settings": "설정 열기",
    "Choose download folder": "다운로드 폴더 선택",
    "Start downloading the video": "영상 다운로드 시작",
    "Remove completed, failed, and cancelled items": "완료·실패·취소 항목 제거",
    "Select download folder…": "다운로드 폴더 선택…",

    # ── Status bar messages ────────────────────────────────────────────────
    "Ready": "준비",
    "Warning: ffmpeg not found — audio extraction may fail.":
        "경고: ffmpeg를 찾을 수 없습니다 — 오디오 추출이 실패할 수 있습니다.",
    "Please enter a URL first.": "먼저 URL을 입력해주세요.",
    "Download cancelled.": "다운로드 취소됨.",
    "Cancelling download…": "다운로드 취소 중…",
    "Could not retry: task not found.": "재시도 불가: 작업을 찾을 수 없습니다.",
    "Retrying download…": "다운로드 재시도 중…",
    "Downloads paused.": "다운로드 일시 정지됨.",
    "Downloads resumed.": "다운로드 재개됨.",
    "URL auto-filled from clipboard.": "클립보드에서 URL을 자동 입력했습니다.",
    "URL loaded from clipboard.": "클립보드에서 URL을 불러왔습니다.",
    "Select Download Folder": "다운로드 폴더 선택",
    "Fetching playlist info…": "재생목록 정보 가져오는 중…",
    "TubeGrab is running in the background.": "TubeGrab이 백그라운드에서 실행 중입니다.",

    # Templates — caller does .format(*args) on the returned string
    "Fetching info for: {} …": "정보 가져오는 중: {} …",
    "Fetching playlist: {}/{} videos…": "재생목록 가져오는 중: {}/{} 영상…",
    "Ready — {}": "준비 — {}",
    "Error: {}": "오류: {}",
    "Playlist error: {}": "재생목록 오류: {}",
    "Download complete: {}": "다운로드 완료: {}",
    "Download failed: {}": "다운로드 실패: {}",
    "Downloading {} file(s) — {} queued": "{}개 파일 다운로드 중 — {}개 대기",
    "Queued {} videos for download": "{}개 영상을 대기열에 추가했습니다",
    "Re-download queued: {}": "재다운로드 대기열에 추가됨: {}",
    "Batch: {} URL added to queue.": "일괄: {}개 URL이 대기열에 추가됨.",
    "Batch: {} URLs added to queue.": "일괄: {}개 URL이 대기열에 추가됨.",
    "yt-dlp update available: {} → {} (updating…)":
        "yt-dlp 업데이트 가능: {} → {} (업데이트 중…)",

    # ── URL input ──────────────────────────────────────────────────────────
    "Enter YouTube URL…": "YouTube URL 입력…",
    "Paste": "붙여넣기",
    "Fetch Info": "정보 가져오기",
    "✔ Valid URL": "✔ 유효한 URL",
    "↳ Playlist detected": "↳ 재생목록 감지됨",
    "✘ Invalid URL": "✘ 잘못된 URL",
    "Paste URL from clipboard": "클립보드에서 URL 붙여넣기",
    "Fetch video information": "영상 정보 가져오기",

    # ── Clipboard banner ───────────────────────────────────────────────────
    "YouTube URL detected in clipboard:": "클립보드에서 YouTube URL 감지됨:",
    "Use This URL": "이 URL 사용",
    "Dismiss": "닫기",

    # ── Download item ──────────────────────────────────────────────────────
    "Cancel": "취소",
    "Open File": "파일 열기",
    "Retry": "재시도",
    "ETA: {}": "예상: {}",
    "Drag to reorder": "드래그하여 순서 변경",
    "Move to top of queue": "맨 위로 이동",
    "Move to bottom of queue": "맨 아래로 이동",
    # Task status labels
    "Pending": "대기 중",
    "Downloading": "다운로드 중",
    "Completed": "완료",
    "Failed": "실패",
    "Cancelled": "취소됨",

    # ── Progress card ──────────────────────────────────────────────────────
    "Total: {}": "전체: {}",
    "Active: {}": "활성: {}",
    "Completed: {}": "완료: {}",

    # ── Settings dialog ────────────────────────────────────────────────────
    "Settings": "설정",
    "Download path:": "다운로드 경로:",
    "Default resolution:": "기본 해상도:",
    "Default format:": "기본 형식:",
    "Default audio bitrate:": "기본 오디오 비트레이트:",
    "Max concurrent downloads:": "최대 동시 다운로드:",
    "Theme:": "테마:",
    "Dark": "다크",
    "Light": "라이트",
    "Follow system": "시스템 따라가기",
    "Always dark": "항상 다크",
    "Always light": "항상 라이트",
    "Following system theme — click to override": "시스템 테마 따라가는 중 — 클릭하여 직접 설정",
    "Language:": "언어:",
    "Notify when download completes": "다운로드 완료 시 알림",
    "Auto-detect YouTube URLs from clipboard on focus":
        "앱 포커스 시 클립보드에서 YouTube URL 자동 감지",
    "Auto-fill silently (no confirmation banner)": "자동 입력 (확인 배너 없음)",
    "Minimize to tray on close (instead of quitting)":
        "닫기 시 트레이로 최소화 (종료 대신)",
    "Show tray notification on download complete": "다운로드 완료 시 트레이 알림 표시",
    "── Sound Notification ──": "── 알림음 ──",
    "Play sound on download complete": "다운로드 완료 시 소리 재생",
    "Default chime (built-in)": "기본 알림음 (내장)",
    "Sound file:": "소리 파일:",
    "Default": "기본값",
    "▶": "▶",
    "Preview sound": "소리 미리 듣기",
    "Select Sound File": "소리 파일 선택",
    "── Filename Template ──": "── 파일명 템플릿 ──",
    "Template:": "템플릿:",
    "Insert:": "삽입:",
    "── Speed Limit ──": "── 속도 제한 ──",
    "Limit download speed": "다운로드 속도 제한",
    "Max speed:": "최대 속도:",
    "── yt-dlp ──": "── yt-dlp ──",
    "Installed version:": "설치된 버전:",
    "Automatically update yt-dlp on startup": "시작 시 yt-dlp 자동 업데이트",
    "Update Now": "지금 업데이트",
    "Updating…": "업데이트 중…",
    "Failed: {}": "실패: {}",
    "Error (settings): {}": "오류: {}",
    "Preview: {}": "미리보기: {}",

    # ── About dialog ───────────────────────────────────────────────────────
    "About TubeGrab (title)": "TubeGrab 정보",
    "Version 1.0.0": "버전 1.0.0",
    "A fast, modern YouTube downloader": "빠르고 현대적인 YouTube 다운로더",
    "Close": "닫기",

    # ── History dialog ─────────────────────────────────────────────────────
    "Download History": "다운로드 기록",
    "Search by title or URL…": "제목 또는 URL로 검색…",
    "Date:": "날짜:",
    "Search": "검색",
    "Filter": "필터",
    "Clear Filter": "필터 지우기",
    "Title": "제목",
    "Channel": "채널",
    "Resolution": "해상도",
    "Format": "형식",
    "Size": "크기",
    "Date": "날짜",
    "Actions": "작업",
    "{} entry": "{}개 항목",
    "{} entries": "{}개 항목",
    "0 entries": "0개 항목",
    "Clear All History": "모든 기록 지우기",
    "↺ Re-download": "↺ 재다운로드",
    "✕ Remove": "✕ 삭제",
    "Are you sure you want to delete all download history?\n\nThis cannot be undone.":
        "모든 다운로드 기록을 삭제하시겠습니까?\n\n이 작업은 되돌릴 수 없습니다.",

    # ── Batch dialog ───────────────────────────────────────────────────────
    "Batch URL Input": "일괄 URL 입력",
    "BATCH URL INPUT": "일괄 URL 입력",
    "Paste one URL per line. Invalid URLs will be automatically filtered out.":
        "URL을 한 줄에 하나씩 붙여넣으세요. 잘못된 URL은 자동으로 필터링됩니다.",
    "Analyze URLs": "URL 분석",
    "Status": "상태",
    "Type": "유형",
    "Playlist": "재생목록",
    "Video": "영상",
    "✔ {} valid": "✔ {}개 유효",
    "✘ {} invalid": "✘ {}개 잘못됨",
    "⬛ {} duplicate": "⬛ {}개 중복",
    "⬛ {} duplicates": "⬛ {}개 중복",
    "{} URL will be queued": "{}개 URL이 대기열에 추가됩니다",
    "{} URLs will be queued": "{}개 URL이 대기열에 추가됩니다",
    "0 URLs will be queued": "0개 URL이 대기열에 추가됩니다",
    "Add to Queue ({})": "대기열에 추가 ({})",

    # ── Playlist dialog ────────────────────────────────────────────────────
    "Playlist Download": "재생목록 다운로드",
    "{} videos": "{}개 영상",
    "Select All": "전체 선택",
    "Deselect All": "전체 해제",
    "{} selected": "{}개 선택됨",
    "Download Selected ({})": "선택 다운로드 ({})",
    "Duration": "길이",

    # ── Thumbnail ──────────────────────────────────────────────────────────
    "Thumbnail:": "썸네일:",
    "Save thumbnail (.jpg)": "썸네일 저장 (.jpg)",
    "Thumbnail only": "썸네일만",
    "── Thumbnail ──": "── 썸네일 ──",
    "Save thumbnail (.jpg) with video by default": "기본적으로 영상과 함께 썸네일(.jpg) 저장",
    "Thumbnail only by default (no video/audio)": "기본적으로 썸네일만 저장 (영상/오디오 제외)",

    # ── Subtitle dialog ────────────────────────────────────────────────────
    "Subtitle Options": "자막 옵션",
    "No subtitle information available. Languages will be requested as-is.":
        "자막 정보를 사용할 수 없습니다. 언어를 그대로 요청합니다.",
    "Select Languages:": "언어 선택:",
    "Hold Ctrl to select multiple languages": "Ctrl 키를 눌러 여러 언어를 선택하세요",
    "Subtitle Format:": "자막 형식:",
    "Include auto-generated subtitles": "자동 생성 자막 포함",
    "Download subtitles only (no video)": "자막만 다운로드 (영상 제외)",
    " (subtitle only)": " (자막만)",

    # ── FFmpeg dialog ──────────────────────────────────────────────────────
    "FFmpeg Not Found": "FFmpeg를 찾을 수 없음",
    "FFmpeg was not found on this system.\n\nAudio extraction (MP3/M4A) and some "
    "video merging features will not work.\n\nPlease install FFmpeg and ensure it "
    "is in your PATH.":
        "이 시스템에서 FFmpeg를 찾을 수 없습니다.\n\n오디오 추출(MP3/M4A) 및 일부 영상 "
        "병합 기능이 작동하지 않습니다.\n\nFFmpeg를 설치하고 PATH에 등록해주세요.",
    "Download FFmpeg": "FFmpeg 다운로드",
    "Continue Anyway": "그냥 계속",

    # ── Drag and drop ──────────────────────────────────────────────────────
    "Drop to fetch video info": "드롭하여 영상 정보 가져오기",
    "Drop .txt file for batch download": ".txt 파일을 드롭하여 일괄 다운로드",
    "Only YouTube URLs or .txt files supported": "YouTube URL 또는 .txt 파일만 지원합니다",
    "URL dropped: {}": "URL 드롭됨: {}",
    "Could not read dropped file.": "드롭된 파일을 읽을 수 없습니다.",

    # ── Startup ────────────────────────────────────────────────────────────
    "── Startup ──": "── 시작 프로그램 ──",
    "Launch TubeGrab on Windows startup": "Windows 시작 시 TubeGrab 자동 실행",
    "Start minimized to tray": "최소화 상태로 시작 (트레이)",
    "✔ Registered in startup": "✔ 시작 프로그램에 등록됨",
    "✗ Not registered": "✗ 등록 안 됨",

    # ── URL History ────────────────────────────────────────────────────────
    "── URL History ──": "── URL 기록 ──",
    "Max saved URLs:": "최대 저장 URL 수:",
    "Clear URL History": "URL 기록 전체 삭제",
    "{} URLs saved": "{}개 URL 저장됨",

    # ── Cookies ────────────────────────────────────────────────────────────
    "── Cookies ──": "── 쿠키 ──",
    "Use a cookies.txt file (exported from your browser) to download members-only, age-restricted, or login-required videos.":
        "멤버십 전용, 연령 제한, 로그인 필요 영상을 다운로드하려면 브라우저에서 내보낸 cookies.txt 파일을 지정하세요.",
    "Path to cookies.txt…": "cookies.txt 경로…",
    "Cookies file:": "쿠키 파일:",
    "Check Status": "상태 확인",
    "Select Cookies File": "쿠키 파일 선택",
    "No file selected": "파일이 선택되지 않음",
    "✗ File not found": "✗ 파일을 찾을 수 없음",
    "✗ File is empty": "✗ 파일이 비어 있음",
    "✗ Cannot read file": "✗ 파일을 읽을 수 없음",
    "✔ Valid cookies file": "✔ 유효한 쿠키 파일",
    "⚠ Unknown format (may still work)": "⚠ 알 수 없는 형식 (작동할 수 있음)",

    # ── After Download ─────────────────────────────────────────────────────
    "── After Download ──": "── 다운로드 후 작업 ──",
    "When a download finishes:": "다운로드 완료 시:",
    "When all downloads finish:": "모든 다운로드 완료 시:",
    "Do nothing": "아무것도 안 함",
    "Open file": "파일 열기",
    "Open folder": "폴더 열기",
    "Shutdown PC": "PC 종료",
    "Sleep": "절전 모드",

    # ── Post-complete countdown dialog ─────────────────────────────────────
    "All Downloads Complete": "모든 다운로드 완료",
    "All downloads have finished.": "모든 다운로드가 완료되었습니다.",
    "PC will shut down in {} seconds.": "{}초 후 PC가 종료됩니다.",
    "PC will sleep in {} seconds.": "{}초 후 PC가 절전 모드로 전환됩니다.",
    "Click Cancel to abort.": "취소하려면 취소를 클릭하세요.",

    # ── Channel subscriptions ──────────────────────────────────────────────
    "☆ Channels": "☆ 채널",
    "Manage channel subscriptions": "채널 구독 관리",
    "Channel Subscriptions": "채널 구독",
    "CHANNEL SUBSCRIPTIONS": "채널 구독",
    "+ Add Channel": "+ 채널 추가",
    "Edit Channel": "채널 편집",
    "Add Channel": "채널 추가",
    "Remove": "삭제",
    "Edit": "편집",
    "↺ Refresh Selected": "↺ 선택 갱신",
    "↺ Refresh All": "↺ 일괄 갱신",
    "↺ Refresh": "↺ 갱신",
    "On": "활성",
    "Max": "최대",
    "Last Checked": "마지막 확인",
    "Actions": "작업",
    "Never": "없음",
    "Channel URL:": "채널 URL:",
    "Auto-detect Name": "이름 자동 감지",
    "Name:": "이름:",
    "Channel name": "채널 이름",
    "Max Videos:": "최대 영상 수:",
    "Save": "저장",
    "Duplicate": "중복",
    "This channel URL is already subscribed.": "이미 구독 중인 채널 URL입니다.",
    "Remove Channel": "채널 삭제",
    "Remove subscription for {}?": "{}의 구독을 삭제할까요?",
    "Already fetching, please wait…": "이미 가져오는 중입니다. 잠시 기다려주세요…",
    "Fetching {}…": "{} 가져오는 중…",
    "Fetching {}: {}/{}…": "{} 가져오는 중: {}/{}…",
    "No new videos found for {}.": "{}에서 새 영상을 찾지 못했습니다.",
    "{} new video(s) found for {}": "{}에서 새 영상 {}개를 찾았습니다",
    "No enabled channels to refresh.": "갱신할 활성 채널이 없습니다.",
    "Refreshing all channels (0/{})…": "모든 채널 갱신 중 (0/{})…",
    "Fetching {}… ({} remaining)": "{} 가져오는 중… ({}개 남음)",
    "Refresh complete — no new videos found.": "갱신 완료 — 새 영상이 없습니다.",
    "Refresh complete — queuing {} new video(s)…": "갱신 완료 — 새 영상 {}개를 대기열에 추가합니다…",
    "New Videos — {}": "새 영상 — {}",
    "Channel subscriptions queued: {} video(s)": "채널 구독: {}개 영상을 대기열에 추가했습니다",

    # ── Tray ───────────────────────────────────────────────────────────────
    "Show Window": "창 표시",
    "Pause Downloads": "다운로드 일시 정지",
    "Resume Downloads": "다운로드 재개",
    "Exit": "종료",
    "TubeGrab — {} download(s) active": "TubeGrab — {}개 다운로드 중",
    "Download failed: {}\n{}": "다운로드 실패: {}\n{}",

    # ── Audio metadata tags ────────────────────────────────────────────
    "── Audio Tags ──": "── 오디오 태그 ──",
    "Auto-tag MP3/M4A with metadata after download":
        "다운로드 후 MP3/M4A 파일에 메타데이터 자동 삽입",
    "Tags written: title, artist, album art, genre, year":
        "삽입 항목: 제목, 아티스트, 앨범아트, 장르, 연도",
    "mutagen not installed — tags will not be written":
        "mutagen 미설치 — 태그 삽입 불가",
    "mutagen installed": "mutagen 설치됨",
    "mutagen status:": "mutagen 상태:",
    "Install mutagen": "mutagen 설치",
    "Installing…": "설치 중…",
    "Install failed: {}": "설치 실패: {}",

    # ── Bookmarks ──────────────────────────────────────────────────────
    "★ Bookmarks": "★ 북마크",
    "Manage URL bookmarks": "URL 북마크 관리",
    "BOOKMARKS": "북마크",
    "Bookmarks": "북마크",
    "Add Bookmark": "★ 북마크 추가",
    "Edit Bookmark": "북마크 편집",
    "Bookmark name": "북마크 이름",
    "Tags:": "태그:",
    "Tags (comma-separated)": "태그 (쉼표로 구분)",
    "e.g. music, tutorial, english": "예: 음악, 강의, 한국어",
    "Filter by tag:": "태그로 필터:",
    "All tags": "모든 태그",
    "Load URL": "URL 불러오기",
    "Remove Bookmark": "북마크 삭제",
    "Remove bookmark for {}?": "{}의 북마크를 삭제할까요?",
    "No bookmarks yet.": "북마크가 없습니다.",
    "URL loaded from bookmark: {}": "북마크에서 URL을 불러왔습니다: {}",
    "Duplicate bookmark": "중복 북마크",
    "This URL is already bookmarked.": "이미 북마크된 URL입니다.",
    "Search by name or URL…": "이름 또는 URL로 검색…",
    "Name:": "이름:",

    # ── Quality Presets ────────────────────────────────────────────────
    "Preset:": "프리셋:",
    "— Quick Preset —": "— 빠른 프리셋 —",
    "QUALITY PRESETS": "품질 프리셋",
    "Quality Presets": "품질 프리셋",
    "Add Preset": "+ 프리셋 추가",
    "Edit Preset": "프리셋 편집",
    "Remove Preset": "프리셋 삭제",
    "Remove preset {}?": "프리셋 {}을(를) 삭제할까요?",
    "Preset applied: {}": "프리셋 적용됨: {}",
    "Preset name:": "프리셋 이름:",
    "e.g. My HD Preset": "예: 나의 HD 프리셋",
    "Bitrate:": "비트레이트:",
    "Built-in": "기본 제공",
    "Custom": "사용자 정의",
    "🎬 High Quality": "🎬 고화질",
    "📱 Data Saver": "📱 데이터 절약",
    "🎵 Audio Only": "🎵 오디오만",
    "Apply Preset": "프리셋 적용",
    "Manage…": "관리…",
    "Add, edit or remove quality presets": "품질 프리셋 추가·편집·삭제",
    "Select a preset to quickly fill resolution, format, and bitrate settings.":
        "프리셋을 선택하면 해상도·형식·비트레이트가 자동으로 채워집니다.",
    "Please enter a preset name.": "프리셋 이름을 입력해주세요.",
    "Type": "유형",

    # ── Pre-Queue dialog ───────────────────────────────────────────────
    "Pre-Queue": "사전 큐",
    "PRE-QUEUE": "사전 큐",
    "Add URLs to preview metadata, then start downloads all at once.":
        "URL을 추가하여 메타데이터를 미리 확인한 후 한 번에 다운로드를 시작합니다.",
    "Add": "추가",
    "Paste All": "전체 붙여넣기",
    "Paste all URLs from clipboard (one per line)":
        "클립보드의 모든 URL 붙여넣기 (한 줄에 하나씩)",
    "No URLs added yet.": "추가된 URL이 없습니다.",
    "Move up": "위로 이동",
    "Move down": "아래로 이동",
    "Fetching…": "가져오는 중…",
    "Clear All": "전체 삭제",
    "Start Downloads ({})": "다운로드 시작 ({})",
    "{} ready": "{}개 준비됨",
    "{} fetching…": "{}개 가져오는 중…",
    "{} error": "{}개 오류",
    "{} items": "{}개 항목",

    # ── Clip dialog ────────────────────────────────────────────────────
    "Clip Options": "구간 다운로드",
    "Clip:": "구간:",
    "Not set": "미설정",
    "Configure clip range\u2026": "구간 설정…",
    "Enable clip (download a specific segment only)": "구간 다운로드 활성화 (특정 구간만 다운로드)",
    "Start time (HH:MM:SS):": "시작 시간 (HH:MM:SS):",
    "End time (HH:MM:SS):": "종료 시간 (HH:MM:SS):",
    "Video duration: {}": "영상 길이: {}",
    "Note: Clipping requires FFmpeg. Cuts may not be frame-accurate without re-encoding.":
        "참고: 구간 다운로드는 FFmpeg가 필요합니다. 재인코딩 없이는 정확한 프레임 단위 자르기가 어려울 수 있습니다.",
    "Invalid start time. Use HH:MM:SS format.": "잘못된 시작 시간입니다. HH:MM:SS 형식을 사용하세요.",
    "Invalid end time. Use HH:MM:SS format.": "잘못된 종료 시간입니다. HH:MM:SS 형식을 사용하세요.",
    "End time must be after start time.": "종료 시간은 시작 시간보다 이후여야 합니다.",
    "{} ~ {}": "{} ~ {}",

    # ── Scheduled downloads ────────────────────────────────────────────
    "⏰ Schedule": "⏰ 예약",
    "Manage scheduled downloads": "예약 다운로드 관리",
    "Scheduled Downloads": "예약 다운로드",
    "SCHEDULED DOWNLOADS": "예약 다운로드",
    "+ Add Schedule": "+ 예약 추가",
    "Add Schedule": "예약 추가",
    "Edit Schedule": "예약 편집",
    "Video URL:": "비디오 URL:",
    "Scheduled Time:": "예약 시간:",
    "Repeat:": "반복:",
    "Once": "한 번",
    "Daily": "매일",
    "Weekly": "매주",
    "URL / Title": "URL / 제목",
    "Scheduled Time": "예약 시간",
    "Repeat": "반복",
    "Next Run": "다음 실행",
    "Remove Schedule": "예약 삭제",
    "Remove scheduled download for {}?": "{}의 예약 다운로드를 삭제할까요?",
    "Schedule added.": "예약이 추가되었습니다.",
    "Schedule removed.": "예약이 삭제되었습니다.",
    "Schedule updated.": "예약이 업데이트되었습니다.",
    "Done": "완료됨",
    "Disabled": "비활성",
    "Scheduled download triggered: {}": "예약 다운로드 시작: {}",
}


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def set_language(lang: str) -> None:
    """Set the active UI language.  Accepted values: ``"en"``, ``"ko"``."""
    global _LANG
    _LANG = lang if lang in ("en", "ko") else "en"


def get_language() -> str:
    """Return the currently active language code."""
    return _LANG


def tr(key: str) -> str:
    """Return the translation of *key* for the active language.

    Falls back to *key* itself when no translation is found, so callers
    can use the English text directly as the key.
    """
    if _LANG == "ko":
        return _KO.get(key, key)
    return key
