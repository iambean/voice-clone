"""Publish selected completed audio files to the owner's iCloud Drive."""

from pathlib import Path
import hashlib, json, re, shutil, subprocess, tempfile, threading
import books
from studio_config import DATA, CODE

CLOUD = Path.home() / "Library/Mobile Documents/com~apple~CloudDocs"
FOLDER = "声线工作台 · 私人书架"
OUTPUT = Path("outputs")
HELPER = (
    DATA / "cloud-status"
    if (DATA / "cloud-status").is_file()
    else CODE / "cloud-status"
)
guard = threading.Lock()


def status(path):
    try:
        return subprocess.run(
            [HELPER, path], capture_output=True, text=True, timeout=6, check=True
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def locate(key):
    info = books.read(key)
    name = info.get("file", "")
    if not info.get("complete") or not re.fullmatch(
        r"Voice-\d{8}-\d{6}-[a-f0-9]{6}\.(wav|mp3)", name
    ):
        raise ValueError("只能发布已完成的有声书")
    audio = OUTPUT / name
    if audio.is_symlink() or not audio.is_file() or not audio.stat().st_size:
        raise ValueError("找不到本地成品，无法安全操作云端副本")
    title = re.sub(r'[\x00-\x1f/\\:*?"<>|]', "_", info["name"]).strip(" .") or "未命名"
    filename = (
        title.encode()[:170].decode(errors="ignore") + " · " + key[:10] + audio.suffix
    )
    return audio, private_target(filename), books.ROOT / key / "icloud.json"


def private_target(filename):
    folder = CLOUD / FOLDER
    dest = folder / filename
    if not CLOUD.is_dir() or status(CLOUD) not in ("pending", "uploading", "uploaded"):
        raise ValueError("未检测到可用的 iCloud 云盘，请检查系统设置和文件夹权限")
    if folder.is_symlink() or dest.is_symlink():
        raise ValueError("私人书架不能使用符号链接")
    if folder.exists() and status(folder) in ("shared", "unknown", "local", "error"):
        raise ValueError("无法确认私人目录状态，请检查是否共享或同步出错")
    if dest.exists() and (not dest.is_file() or status(dest) == "shared"):
        raise ValueError("目标文件已共享或类型异常，已停止操作")
    return dest


def describe(key):
    with guard:
        audio, dest, record = locate(key)
        return dict(
            name=dest.name,
            folder=FOLDER,
            size=audio.stat().st_size,
            state=status(dest) if dest.exists() else "absent",
            managed=record.is_file(),
        )


def publish(key):
    with guard:
        audio, dest, record = locate(key)
        checksum = copy_audio(audio, dest, record)
        record.write_text(json.dumps(dict(name=dest.name, checksum=checksum)))
    return describe(key)


def withdraw(key):
    with guard:
        audio, dest, record = locate(key)
        if not record.is_file() or not dest.is_file():
            raise ValueError("没有可撤回的工作台发布副本")
        meta = json.loads(record.read_text())
        if (
            meta["name"] != dest.name
            or digest(audio) != meta["checksum"]
            or digest(dest) != meta["checksum"]
        ):
            raise ValueError("文件已被修改，已保留两份文件，请手动核对")
        dest.unlink()
        record.unlink()
    return describe(key)


def reveal(key):
    with guard:
        _, dest, _ = locate(key)
        if not dest.exists():
            raise ValueError("尚未发布")
        subprocess.run(["/usr/bin/open", "-R", dest], check=True, timeout=8)
        return dict(ok=True)


def delete_book(key, cloud=False):
    """Remove a book from the shelf. Keep local files recoverable outside the served paths."""
    if type(cloud) is not bool:
        raise ValueError("请选择是否同步删除 iCloud 副本")
    with guard:
        info = books.read(key)
        folder = books.ROOT / key
        name = info.get("file", "")
        if (
            folder.is_symlink()
            or (folder / "book.json").is_symlink()
            or info.get("id") != key
            or not re.fullmatch(r"Voice-\d{8}-\d{6}-" + key[:6] + r"\.(mp3|wav)", name)
        ):
            raise ValueError("书籍记录异常，未删除")
        audio = OUTPUT / name
        if audio.is_symlink() or (audio.exists() and not audio.is_file()):
            raise ValueError("本地音频路径异常，未删除")
        if cloud:
            _, dest, record = locate(key)
            if not record.is_file() or record.is_symlink() or not dest.is_file():
                raise ValueError("未找到工作台发布的 iCloud 文件，已保留本地书籍")
            meta = json.loads(record.read_text())
            if (
                meta["name"] != dest.name
                or digest(audio) != meta["checksum"]
                or digest(dest) != meta["checksum"]
            ):
                raise ValueError("音频已被修改，未删除，请核对本地和 iCloud 文件")
        trash = OUTPUT / ".book-trash"
        trash.mkdir(mode=0o700, exist_ok=True)
        if trash.is_symlink():
            raise ValueError("本地回收目录异常")
        backup = trash / key
        if backup.exists() or backup.is_symlink():
            raise ValueError("本地回收目录冲突")
        folder.rename(backup)
        try:
            if audio.exists():
                audio.rename(backup / name)
            if cloud:
                dest.unlink()
        except OSError:
            if (backup / name).exists():
                (backup / name).rename(audio)
            backup.rename(folder)
            raise
        return dict(ok=True, cloud=cloud)


def publish_completed(info):
    if not info.get("complete") or not books.auto_publish(info):
        return None
    key = info["id"]
    try:
        result = publish(key)
        if result["state"] == "uploaded":
            return "本地成品已保存，iCloud 已确认上传"
        if result["state"] == "error":
            return "本地成品已保存，iCloud 同步异常，请在访达中检查"
        return "本地成品已保存，已写入 iCloud 云盘，等待同步确认"
    except Exception as exc:
        print("iCloud 自动发布异常", exc, flush=True)
        if (books.ROOT / key / "icloud.json").is_file():
            return "本地成品已保存，已复制到云盘目录，请刷新上传状态"
        return "本地成品已保存，自动发布失败，请在书架手动重试"
    finally:
        (books.ROOT / key / "publish-on-complete.json").unlink(missing_ok=True)


def copy_audio(audio, dest, record=None):
    dest.parent.mkdir(mode=0o700, exist_ok=True)
    checksum = digest(audio)
    if dest.exists():
        if record is None or not record.exists() or digest(dest) != checksum:
            raise ValueError("已有同名文件，未覆盖。请先检查 iCloud 云盘")
    else:
        with tempfile.TemporaryDirectory(prefix=".publish-", dir=dest.parent) as tmp:
            partial = Path(tmp) / "audio.part"
            shutil.copyfile(audio, partial)
            if digest(partial) != checksum:
                raise ValueError("复制校验未通过，请重试")
            if dest.exists() or dest.is_symlink():
                raise ValueError("目录内容已变更，请刷新")
            partial.rename(dest)
    return checksum


def publish_recording(filename, title):
    if not re.fullmatch(r"Voice-\d{8}-\d{6}-[a-f0-9]{6}\.(wav|mp3)", filename):
        raise ValueError("无效的音频文件名")
    audio = OUTPUT / filename
    if audio.is_symlink() or not audio.is_file():
        raise ValueError("未找到成品")
    label = re.sub(r'[\x00-\x1f/\\:*?"<>|]', "_", title).strip(" .")[:40] or "口播"
    with guard:
        dest = private_target(
            label
            + " · "
            + hashlib.sha256(filename.encode()).hexdigest()[:10]
            + audio.suffix
        )
        copy_audio(audio, dest)
        return "音频已保存，已提交 iCloud 同步"
