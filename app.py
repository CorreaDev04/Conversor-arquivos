"""
NexaFlow Converter
Sistema web local em Flask para conversao de arquivos.

Execucao local:
    python app.py

Execucao sem abrir o navegador automaticamente:
    python app.py --no-browser

Build com PyInstaller:
    1. Crie e ative um ambiente virtual.
    2. Instale as dependencias:
       pip install -r requirements.txt
    3. Gere o executavel:
       python -m PyInstaller --noconfirm NexaFlowConverter.spec

Observacao:
    Em Linux/macOS, troque o separador do --add-data de ponto e virgula
    para dois pontos, por exemplo: "templates:templates".

Dependencias de conversao:
    - PDF -> DOCX usa pdf2docx.
    - DOCX -> PDF usa docx2pdf no Windows/macOS com Microsoft Word instalado.
    - Imagem -> PDF usa Pillow.

O executavel gerado pelo PyInstaller inclui o interpretador Python e permite
rodar no cliente sem instalar Python separadamente. Bibliotecas externas usadas
pela conversao precisam estar instaladas no ambiente antes do build.
"""

from __future__ import annotations

import argparse
import logging
import os
import secrets
import socket
import sqlite3
import sys
import tempfile
import threading
import time
import uuid
import webbrowser
from datetime import datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Callable
from urllib.parse import urlparse

from flask import (
    Flask,
    flash,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
)
from werkzeug.utils import secure_filename


def resolve_data_dir() -> Path:
    """Resolve uma pasta gravavel para banco, logs e arquivos convertidos."""
    env_dir = os.environ.get("NEXAFLOW_DATA_DIR")
    candidates: list[Path] = []

    if env_dir:
        candidates.append(Path(env_dir))

    if getattr(sys, "frozen", False):
        local_app_data = os.environ.get("LOCALAPPDATA")
        if local_app_data:
            candidates.append(Path(local_app_data) / "NexaFlow" / "Converter")
        candidates.append(Path.home() / "AppData" / "Local" / "NexaFlow" / "Converter")
        candidates.append(Path(sys.executable).resolve().parent / "data")
    else:
        candidates.append(Path(__file__).resolve().parent)

    candidates.append(Path(tempfile.gettempdir()) / "NexaFlow" / "Converter")

    for candidate in candidates:
        try:
            candidate.mkdir(parents=True, exist_ok=True)
            probe = candidate / ".write_test"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink(missing_ok=True)
            return candidate
        except OSError:
            continue

    raise RuntimeError("Nenhuma pasta gravavel disponivel para o NexaFlow Converter.")


APP_NAME = "NexaFlow Converter"
APP_VERSION = "1.0.0"
HOST = "127.0.0.1"
PORT = 5000
MAX_UPLOAD_MB = 50
RETENTION_DAYS = 7

BASE_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
PROJECT_DIR = Path(__file__).resolve().parent
DATA_DIR = resolve_data_dir()
UPLOAD_DIR = DATA_DIR / "uploads"
OUTPUT_DIR = DATA_DIR / "outputs"
LOG_DIR = DATA_DIR / "logs"
DATABASE_PATH = DATA_DIR / "nexaflow_history.db"
SECRET_KEY_PATH = DATA_DIR / ".secret_key"

CONVERSIONS = {
    "pdf_to_docx": {
        "label": "PDF para DOCX",
        "input": {".pdf"},
        "output": ".docx",
    },
    "docx_to_pdf": {
        "label": "DOCX para PDF",
        "input": {".docx"},
        "output": ".pdf",
    },
    "image_to_pdf": {
        "label": "Imagem para PDF",
        "input": {".jpg", ".jpeg", ".png", ".webp", ".bmp"},
        "output": ".pdf",
    },
    "txt_to_pdf": {
        "label": "TXT para PDF",
        "input": {".txt"},
        "output": ".pdf",
    },
}


def create_app() -> Flask:
    """Cria e configura a aplicacao Flask."""
    ensure_directories()
    configure_logging()

    app = Flask(
        __name__,
        template_folder=str(BASE_DIR / "templates"),
        static_folder=str(BASE_DIR / "static"),
    )
    app.config["SECRET_KEY"] = os.environ.get("NEXAFLOW_SECRET_KEY", load_or_create_secret_key())
    app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_MB * 1024 * 1024
    app.config["UPLOAD_FOLDER"] = str(UPLOAD_DIR)
    app.config["OUTPUT_FOLDER"] = str(OUTPUT_DIR)

    init_database()
    cleanup_old_files()
    register_routes(app)
    register_error_handlers(app)
    return app


def ensure_directories() -> None:
    """Garante que as pastas de trabalho existam no modo script e no .exe."""
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    LOG_DIR.mkdir(parents=True, exist_ok=True)


def configure_logging() -> None:
    """Configura logs rotativos para suporte comercial e diagnostico em cliente."""
    log_path = LOG_DIR / "nexaflow.log"
    handler = RotatingFileHandler(log_path, maxBytes=1_000_000, backupCount=5, encoding="utf-8")
    handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)s [%(name)s] %(message)s")
    )

    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)
    if not any(isinstance(existing, RotatingFileHandler) for existing in root_logger.handlers):
        root_logger.addHandler(handler)


def load_or_create_secret_key() -> str:
    """Cria uma chave local persistente para sessoes Flask."""
    if SECRET_KEY_PATH.exists():
        return SECRET_KEY_PATH.read_text(encoding="utf-8").strip()

    secret_key = secrets.token_hex(32)
    SECRET_KEY_PATH.write_text(secret_key, encoding="utf-8")
    return secret_key


def init_database() -> None:
    """Cria a tabela de historico simples em SQLite."""
    with sqlite3.connect(DATABASE_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS conversions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                original_name TEXT NOT NULL,
                output_name TEXT,
                conversion_type TEXT NOT NULL,
                status TEXT NOT NULL,
                message TEXT,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.commit()


def register_routes(app: Flask) -> None:
    """Registra as rotas HTTP do sistema."""

    @app.get("/")
    def index():
        history = get_history(limit=8)
        return render_template(
            "index.html",
            app_name=APP_NAME,
            conversions=CONVERSIONS,
            history=history,
            max_upload_mb=MAX_UPLOAD_MB,
            app_version=APP_VERSION,
            data_dir=DATA_DIR,
        )

    @app.get("/health")
    def health():
        return {
            "app": APP_NAME,
            "version": APP_VERSION,
            "status": "ok",
            "data_dir": str(DATA_DIR),
        }

    @app.post("/convert")
    def convert():
        uploaded_file = request.files.get("file")
        conversion_key = request.form.get("conversion_type", "")

        if conversion_key not in CONVERSIONS:
            flash("Selecione um tipo de conversao valido.", "error")
            return redirect(url_for("index"))

        if not uploaded_file or uploaded_file.filename == "":
            flash("Selecione um arquivo para converter.", "error")
            return redirect(url_for("index"))

        filename = secure_filename(uploaded_file.filename)
        if not filename:
            flash("Nome de arquivo invalido.", "error")
            return redirect(url_for("index"))

        conversion = CONVERSIONS[conversion_key]
        input_ext = Path(filename).suffix.lower()
        if input_ext not in conversion["input"]:
            allowed = ", ".join(sorted(conversion["input"]))
            flash(f"Arquivo invalido para esta conversao. Permitido: {allowed}.", "error")
            save_history(filename, None, conversion["label"], "Erro", "Extensao invalida")
            return redirect(url_for("index"))

        token = uuid.uuid4().hex[:10]
        safe_stem = Path(filename).stem[:80] or "arquivo"
        stored_name = f"{safe_stem}-{token}{input_ext}"
        output_name = f"{safe_stem}-{token}{conversion['output']}"
        input_path = UPLOAD_DIR / stored_name
        output_path = OUTPUT_DIR / output_name

        uploaded_file.save(input_path)

        try:
            logging.info("Iniciando conversao %s para %s", filename, conversion["label"])
            run_conversion(conversion_key, input_path, output_path)
        except Exception as exc:
            message = friendly_error(exc)
            logging.exception("Erro ao converter %s", filename)
            save_history(filename, None, conversion["label"], "Erro", message)
            flash(message, "error")
            return redirect(url_for("index"))

        logging.info("Conversao concluida: %s", output_name)
        save_history(filename, output_name, conversion["label"], "Sucesso", "Arquivo convertido")
        flash("Conversao concluida com sucesso.", "success")
        return render_template(
            "result.html",
            app_name=APP_NAME,
            output_name=output_name,
            original_name=filename,
            conversion_label=conversion["label"],
        )

    @app.get("/download/<path:filename>")
    def download(filename: str):
        safe_name = secure_filename(filename)
        return send_from_directory(OUTPUT_DIR, safe_name, as_attachment=True)

    @app.get("/history")
    def history():
        return render_template(
            "history.html",
            app_name=APP_NAME,
            history=get_history(limit=100),
        )

    @app.post("/history/clear")
    def clear_history_route():
        deleted_rows = clear_history()
        logging.info("Historico apagado: %s registros removidos", deleted_rows)
        flash(f"Historico apagado com sucesso. {deleted_rows} registro(s) removido(s).", "success")
        return redirect(url_for("history"))

    @app.get("/support")
    def support():
        return render_template(
            "support.html",
            app_name=APP_NAME,
            app_version=APP_VERSION,
            data_dir=DATA_DIR,
            log_path=LOG_DIR / "nexaflow.log",
            database_path=DATABASE_PATH,
        )


def register_error_handlers(app: Flask) -> None:
    """Define respostas amigaveis para erros comuns."""

    @app.errorhandler(413)
    def file_too_large(_error):
        flash(f"O arquivo excede o limite de {MAX_UPLOAD_MB} MB.", "error")
        return redirect(url_for("index"))

    @app.errorhandler(404)
    def not_found(_error):
        return render_template(
            "error.html",
            app_name=APP_NAME,
            title="Pagina nao encontrada",
            message="O endereco solicitado nao existe no NexaFlow Converter.",
        ), 404

    @app.errorhandler(500)
    def internal_error(error):
        logging.exception("Erro interno no servidor local: %s", error)
        return render_template(
            "error.html",
            app_name=APP_NAME,
            title="Erro interno",
            message="Nao foi possivel concluir a operacao. Consulte os logs de suporte.",
        ), 500


def run_conversion(conversion_key: str, input_path: Path, output_path: Path) -> None:
    """Executa a conversao escolhida."""
    handlers: dict[str, Callable[[Path, Path], None]] = {
        "pdf_to_docx": convert_pdf_to_docx,
        "docx_to_pdf": convert_docx_to_pdf,
        "image_to_pdf": convert_image_to_pdf,
        "txt_to_pdf": convert_txt_to_pdf,
    }
    handlers[conversion_key](input_path, output_path)

    if not output_path.exists() or output_path.stat().st_size == 0:
        raise RuntimeError("A conversao nao gerou um arquivo valido.")


def convert_pdf_to_docx(input_path: Path, output_path: Path) -> None:
    """Converte PDF para DOCX usando pdf2docx."""
    try:
        from pdf2docx import Converter
    except ImportError as exc:
        raise RuntimeError("Instale a dependencia pdf2docx para converter PDF em DOCX.") from exc

    converter = Converter(str(input_path))
    try:
        converter.convert(str(output_path), start=0, end=None)
    finally:
        converter.close()


def convert_docx_to_pdf(input_path: Path, output_path: Path) -> None:
    """Converte DOCX para PDF usando docx2pdf."""
    try:
        from docx2pdf import convert as docx2pdf_convert
    except ImportError as exc:
        raise RuntimeError("Instale a dependencia docx2pdf para converter DOCX em PDF.") from exc

    docx2pdf_convert(str(input_path), str(output_path))


def convert_image_to_pdf(input_path: Path, output_path: Path) -> None:
    """Converte imagens comuns para PDF usando Pillow."""
    try:
        from PIL import Image
    except ImportError as exc:
        raise RuntimeError("Instale a dependencia Pillow para converter imagens em PDF.") from exc

    with Image.open(input_path) as image:
        rgb_image = image.convert("RGB")
        rgb_image.save(output_path, "PDF", resolution=100.0)


def convert_txt_to_pdf(input_path: Path, output_path: Path) -> None:
    """Converte texto simples para PDF usando reportlab."""
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas
    except ImportError as exc:
        raise RuntimeError("Instale a dependencia reportlab para converter TXT em PDF.") from exc

    text = input_path.read_text(encoding="utf-8", errors="replace")
    pdf = canvas.Canvas(str(output_path), pagesize=A4)
    width, height = A4
    x = 48
    y = height - 56
    line_height = 14

    pdf.setTitle(input_path.stem)
    pdf.setFont("Helvetica", 10)

    for raw_line in text.splitlines() or [""]:
        line = raw_line
        while len(line) > 105:
            pdf.drawString(x, y, line[:105])
            line = line[105:]
            y -= line_height
            if y < 56:
                pdf.showPage()
                pdf.setFont("Helvetica", 10)
                y = height - 56

        pdf.drawString(x, y, line)
        y -= line_height
        if y < 56:
            pdf.showPage()
            pdf.setFont("Helvetica", 10)
            y = height - 56

    pdf.save()


def save_history(
    original_name: str,
    output_name: str | None,
    conversion_type: str,
    status: str,
    message: str,
) -> None:
    """Persiste o resultado da conversao no historico local."""
    with sqlite3.connect(DATABASE_PATH) as conn:
        conn.execute(
            """
            INSERT INTO conversions
                (original_name, output_name, conversion_type, status, message, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                original_name,
                output_name,
                conversion_type,
                status,
                message,
                datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
            ),
        )
        conn.commit()


def get_history(limit: int = 20) -> list[sqlite3.Row]:
    """Retorna os registros recentes do historico."""
    with sqlite3.connect(DATABASE_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """
            SELECT original_name, output_name, conversion_type, status, message, created_at
            FROM conversions
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return list(rows)


def clear_history() -> int:
    """Remove todos os registros do historico sem apagar arquivos convertidos."""
    with sqlite3.connect(DATABASE_PATH) as conn:
        cursor = conn.execute("DELETE FROM conversions")
        conn.commit()
        return cursor.rowcount


def cleanup_old_files() -> None:
    """Remove uploads e outputs antigos para controlar uso de disco."""
    retention_seconds = RETENTION_DAYS * 24 * 60 * 60
    now = time.time()
    for folder in (UPLOAD_DIR, OUTPUT_DIR):
        for path in folder.iterdir():
            if path.name == ".gitkeep" or not path.is_file():
                continue
            try:
                if now - path.stat().st_mtime > retention_seconds:
                    path.unlink()
                    logging.info("Arquivo antigo removido: %s", path)
            except OSError:
                logging.warning("Nao foi possivel remover arquivo antigo: %s", path)


def friendly_error(error: Exception) -> str:
    """Padroniza mensagens exibidas para o usuario."""
    text = str(error).strip()
    if text:
        return text
    return "Nao foi possivel converter o arquivo. Verifique o formato e tente novamente."


def open_browser_when_ready(url: str) -> None:
    """Abre o navegador local depois que o servidor inicia."""
    parsed_url = urlparse(url)
    host = parsed_url.hostname or HOST
    port = parsed_url.port or PORT
    deadline = time.time() + 10
    while time.time() < deadline:
        try:
            with socket.create_connection((host, port), timeout=0.4):
                webbrowser.open(url)
                return
        except OSError:
            time.sleep(0.2)


def is_port_available(host: str, port: int) -> bool:
    """Verifica se a porta esta disponivel para iniciar o servidor local."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((host, port))
        except OSError:
            return False
    return True


def resolve_port(host: str, preferred_port: int) -> int:
    """Usa a porta preferida ou escolhe uma porta livre proxima."""
    if is_port_available(host, preferred_port):
        return preferred_port

    for port in range(preferred_port + 1, preferred_port + 50):
        if is_port_available(host, port):
            print(f"Porta {preferred_port} ocupada. Usando http://{host}:{port}")
            return port

    raise RuntimeError("Nenhuma porta local disponivel para iniciar o NexaFlow Converter.")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=APP_NAME)
    parser.add_argument("--host", default=HOST, help="Endereco do servidor local.")
    parser.add_argument("--port", default=PORT, type=int, help="Porta do servidor local.")
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="Nao abrir o navegador automaticamente.",
    )
    return parser.parse_args()


app = create_app()


if __name__ == "__main__":
    args = parse_args()
    port = resolve_port(args.host, args.port)
    local_url = f"http://{args.host}:{port}"
    if not args.no_browser:
        threading.Thread(target=open_browser_when_ready, args=(local_url,), daemon=True).start()
    print(f"{APP_NAME} rodando em {local_url}")
    app.run(host=args.host, port=port, debug=False, use_reloader=False)
