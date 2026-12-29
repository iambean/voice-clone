"""Build the optional per-user macOS background app. No elevated privileges."""

import json, os, plistlib, shutil, socket, subprocess, sys, sysconfig, tempfile, time
from urllib.error import URLError
from pathlib import Path

SRC = Path(__file__).resolve().parent
sys.path.insert(0, str(SRC.parent))
from studio_config import CODE, DATA, PORT

LABEL = "org.voiceclone.studio"
NAME = "声线工作台"
APP = Path.home() / "Applications" / (NAME + ".app")
AGENT = Path.home() / "Library/LaunchAgents" / (LABEL + ".plist")
DOMAIN = f"gui/{os.getuid()}"
LOG = DATA / ".studio-logs"


def run(*args, cwd=None):
    subprocess.run(args, cwd=cwd, check=True)


def build(out, remote=None):
    """An external connector can be bundled locally; standard builds are local only."""
    app = out / APP.name
    LOG.mkdir(parents=True, exist_ok=True)
    root = app / "Contents"
    for d in ("Helpers", "Resources", "MacOS"):
        (root / d).mkdir(parents=True)
    icons = out / "Voice.iconset"
    icons.mkdir()
    run("swift", SRC / "icon.swift", icons)
    run("iconutil", "-c", "icns", icons, "-o", root / "Resources/AppIcon.icns")
    meta = dict(
        CFBundleName=NAME,
        CFBundleDisplayName=NAME,
        CFBundleExecutable=NAME,
        CFBundleIdentifier=LABEL,
        CFBundleIconFile="AppIcon.icns",
        CFBundlePackageType="APPL",
        CFBundleVersion="1",
        CFBundleShortVersionString="1.0",
        LSUIElement=True,
        VoiceStudioSource=str(CODE),
        VoiceStudioPort=PORT,
    )
    (root / "Info.plist").write_bytes(plistlib.dumps(meta))
    cfg = {
        "PORT_STRING": str(PORT),
        "DATA_DIR": str(DATA),
        "STUDIO": str(CODE),
        "PYTHON_BIN": sys.executable,
        "LOG_DIR": str(remote or LOG),
    }
    if remote:
        cfg["REMOTE"] = str(remote)

    def define(key, value):
        return "-D" + key + "=" + json.dumps(value, ensure_ascii=False)

    lib = Path(sysconfig.get_config_var("LIBDIR")) / sysconfig.get_config_var(
        "LDLIBRARY"
    )
    helper = root / "Helpers" / (NAME + "·合成服务")
    run(
        "clang",
        "-Wall",
        "-O2",
        define("PYLIB", str(lib)),
        SRC / "interpreter.c",
        "-o",
        helper,
    )
    if remote:
        shutil.copyfile(helper, root / "Helpers" / (NAME + "·身份验证"))
        os.chmod(root / "Helpers" / (NAME + "·身份验证"), 0o700)
    run(
        "clang",
        "-Wall",
        "-O2",
        *[define(k, v) for k, v in cfg.items()],
        SRC / "main.c",
        "-o",
        root / "MacOS" / NAME,
    )
    run("codesign", "--force", "--deep", "--sign", "-", app)
    run("codesign", "--verify", "--strict", "--deep", app)
    run("swift", SRC / "label.swift", root / "MacOS" / NAME, cwd=root / "Resources")
    run("codesign", "--verify", "--deep", app)
    return app


def check_idle(port):
    import urllib.request

    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(
        f"http://127.0.0.1:{port}/status", timeout=4
    ) as resp:
        state = json.load(resp)
    if state.get("app") != "VoiceStudio" or state.get("phase") == "busy":
        raise SystemExit("请等工作台任务完成再操作。")


def install():
    if APP.exists() or AGENT.exists() or APP.is_symlink() or AGENT.is_symlink():
        raise SystemExit("已有同名应用或登录项，未覆盖。")
    with socket.socket() as sock:
        try:
            sock.bind(("127.0.0.1", PORT))
        except OSError:
            raise SystemExit(f"端口 {PORT} 已使用。请先关闭前台工作台。")
    for folder in [APP.parent, AGENT.parent, LOG]:
        folder.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=APP.parent) as tmp:
        build(Path(tmp)).rename(APP)
    spec = dict(
        Label=LABEL,
        AssociatedBundleIdentifiers=[LABEL],
        ProgramArguments=[str(APP / "Contents/MacOS" / NAME), "--background"],
        RunAtLoad=True,
        KeepAlive=True,
        ThrottleInterval=15,
        StandardErrorPath=str(LOG / "background.log"),
        StandardOutPath=str(LOG / "background.log"),
        Umask=63,
    )
    created = False
    loaded = False
    try:
        with AGENT.open("xb") as f:
            created = True
            plistlib.dump(spec, f)
        run("launchctl", "bootstrap", DOMAIN, AGENT)
        loaded = True
        for _ in range(30):
            try:
                check_idle(PORT)
                break
            except URLError:
                time.sleep(0.5)
        else:
            raise SystemExit("服务未正常启动，请查看 .studio-logs 下的日志。")
    except BaseException:
        if loaded:
            subprocess.run(["launchctl", "bootout", DOMAIN, AGENT])
        if created:
            AGENT.unlink(missing_ok=True)
        shutil.rmtree(APP)
        raise
    print(f"已安装 {APP}，登录后自动运行。双击应用打开本地工作台。")


def uninstall():
    if APP.is_symlink() or AGENT.is_symlink():
        raise SystemExit("不能卸载符号链接")
    meta = plistlib.loads((APP / "Contents/Info.plist").read_bytes())
    spec = plistlib.loads(AGENT.read_bytes())
    if (
        meta.get("CFBundleIdentifier") != LABEL
        or meta.get("VoiceStudioSource") != str(CODE)
        or spec.get("Label") != LABEL
        or spec.get("ProgramArguments")
        != [str(APP / "Contents/MacOS" / NAME), "--background"]
    ):
        raise SystemExit("不是此副本安装的后台应用，未修改。")
    if (
        subprocess.run(
            ["launchctl", "print", DOMAIN + "/" + LABEL],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        ).returncode
        == 0
    ):
        try:
            check_idle(meta["VoiceStudioPort"])
        except URLError as e:
            if not isinstance(e.reason, ConnectionRefusedError):
                raise
        run("launchctl", "bootout", DOMAIN, AGENT)
    AGENT.unlink()
    shutil.rmtree(APP)
    print("已卸载后台应用，保留工作台、录音、模型和书架。")


if __name__ == "__main__":
    os.umask(0o077)
    if sys.argv[1:] == ["install"]:
        install()
    elif sys.argv[1:] == ["uninstall"]:
        uninstall()
    elif len(sys.argv) == 3 and sys.argv[1] == "build":
        build(Path(sys.argv[2]).resolve())
    else:
        raise SystemExit("manage.py install | uninstall | build DIR")
