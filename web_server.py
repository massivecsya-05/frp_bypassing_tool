#!/usr/bin/env python3
"""Local web server for the FRP Bypass Tool UI."""

import threading
import webbrowser
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory

import frp_bypass as core

WEB_DIR = Path(__file__).parent / "web"
DEFAULT_PORT = 8765

app = Flask(__name__, static_folder=str(WEB_DIR), static_url_path="")
_operation_lock = threading.Lock()


@app.route("/")
def index():
    return send_from_directory(WEB_DIR, "index.html")


@app.route("/api/status")
def api_status():
    missing = core.get_missing_tools()
    return jsonify({
        "ready": len(missing) == 0,
        "missing_tools": missing,
        "rich_available": core.RICH_AVAILABLE,
    })


@app.route("/api/device")
def api_device():
    state = core.check_device_state()
    detected = core.detect_brand_from_state(state)
    return jsonify({"state": state, "detected_brand": detected})


@app.route("/api/brands")
def api_brands():
    return jsonify({"brands": core.get_brands_list()})


@app.route("/api/brands/<brand_id>")
def api_brand_details(brand_id):
    try:
        return jsonify(core.get_brand_details(brand_id))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 404


@app.route("/api/detect-brand")
def api_detect_brand():
    state = core.check_device_state()
    return jsonify({"brand": core.detect_brand_from_state(state)})


@app.route("/api/reports")
def api_reports():
    return jsonify({"reports": core.list_reports()})


@app.route("/api/reports/<filename>")
def api_report_content(filename):
    try:
        content = core.read_report(filename)
        return jsonify({"name": Path(filename).name, "content": content})
    except FileNotFoundError as exc:
        return jsonify({"error": str(exc)}), 404


@app.route("/api/screens")
def api_screens():
    from visual_guides import COMMON_SCREENS
    return jsonify({"screens": COMMON_SCREENS})


@app.route("/api/screen-help", methods=["POST"])
def api_screen_help():
    data = request.get_json(silent=True) or {}
    brand_id = data.get("brand", "generic")
    screen_id = data.get("screen_id")
    upload_filename = data.get("upload_filename")

    if not screen_id:
        return jsonify({"error": "screen_id is required."}), 400

    try:
        guidance = core.get_screen_guidance(brand_id, screen_id)
        if upload_filename:
            guidance["upload_filename"] = Path(upload_filename).name
            guidance["upload_url"] = f"/api/uploads/{Path(upload_filename).name}"
        return jsonify(guidance)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@app.route("/api/upload-screen", methods=["POST"])
def api_upload_screen():
    if "screenshot" not in request.files:
        return jsonify({"error": "No screenshot file in request."}), 400
    try:
        meta = core.save_uploaded_image(request.files["screenshot"])
        return jsonify(meta)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@app.route("/api/uploads/<filename>")
def api_upload_file(filename):
    safe = Path(filename).name
    return send_from_directory(core.UPLOAD_DIR, safe)


@app.route("/api/auto-bypass", methods=["POST"])
def api_auto_bypass():
    if not _operation_lock.acquire(blocking=False):
        return jsonify({"error": "Another operation is already running."}), 409

    try:
        data = request.get_json(silent=True) or {}
        brand_id = data.get("brand")
        missing = core.get_missing_tools()
        if missing:
            return jsonify({"error": f"Missing tools: {', '.join(missing)}"}), 503

        result = core.run_auto_bypass_action(brand_id=brand_id)
        if not result.get("success") and result.get("next_step") in ("connect", "authorize", "manual"):
            return jsonify(result), 400
        return jsonify(result)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500
    finally:
        _operation_lock.release()


@app.route("/api/google-account-remove", methods=["POST"])
def api_google_account_remove():
    if not _operation_lock.acquire(blocking=False):
        return jsonify({"error": "Another operation is already running."}), 409

    try:
        missing = core.get_missing_tools()
        if missing:
            return jsonify({"error": f"Missing tools: {', '.join(missing)}"}), 503

        result = core.run_google_removal_action()
        if result.get("error"):
            return jsonify(result), 400
        return jsonify(result)
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500
    finally:
        _operation_lock.release()


@app.route("/api/partition-wipe", methods=["POST"])
def api_partition_wipe():
    if not _operation_lock.acquire(blocking=False):
        return jsonify({"error": "Another operation is already running."}), 409

    try:
        data = request.get_json(silent=True) or {}
        brand_id = data.get("brand")
        if not brand_id:
            state = core.check_device_state()
            brand_id = core.detect_brand_from_state(state) or "generic"

        missing = core.get_missing_tools()
        if missing:
            return jsonify({"error": f"Missing tools: {', '.join(missing)}"}), 503

        result = core.run_partition_wipe_action(brand_id)
        return jsonify(result)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500
    finally:
        _operation_lock.release()


@app.route("/api/bypass", methods=["POST"])
def api_bypass():
    if not _operation_lock.acquire(blocking=False):
        return jsonify({"error": "Another operation is already running."}), 409

    try:
        data = request.get_json(silent=True) or {}
        brand_id = data.get("brand")
        action = data.get("action")

        if not brand_id or action not in ("adb", "fastboot"):
            return jsonify({"error": "Provide brand and action (adb or fastboot)."}), 400

        missing = core.get_missing_tools()
        if missing:
            return jsonify({"error": f"Missing tools: {', '.join(missing)}"}), 503

        result = core.run_bypass_action(brand_id, action)
        if result.get("error"):
            return jsonify(result), 400
        return jsonify(result)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500
    finally:
        _operation_lock.release()


def run_web_server(host: str = "127.0.0.1", port: int = DEFAULT_PORT, open_browser: bool = True) -> None:
    """Start the local web UI server."""
    missing = core.get_missing_tools()
    if missing:
        print(f"Warning: missing tools: {', '.join(missing)}")
        print("Install Android Platform Tools: winget install --id Google.PlatformTools -e")

    url = f"http://{host}:{port}"
    print(f"FRP Bypass Tool v4.0 — Web UI running at {url}")
    print("Authorized security assessment only. Press Ctrl+C to stop.")

    if open_browser:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()

    app.run(host=host, port=port, debug=False, threaded=True)


if __name__ == "__main__":
    run_web_server()
