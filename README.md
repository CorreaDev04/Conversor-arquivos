# NexaFlow Converter

Sistema web local em Python + Flask para conversao de arquivos, com interface SaaS local e preparo para empacotamento em `.exe` com PyInstaller.

## Recursos

- Upload de arquivos com validacao de extensao e limite de tamanho.
- Conversoes: PDF para DOCX, DOCX para PDF, imagem para PDF e TXT para PDF.
- Download do arquivo convertido.
- Feedback visual de sucesso e erro.
- Historico simples em SQLite.
- Abertura automatica no navegador.
- Fallback automatico para outra porta local se `5000` estiver ocupada.
- Rota de saude em `/health` para validar se o servidor iniciou.
- Estrutura pronta para uso local e adaptacao comercial.

## Como executar

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

Depois acesse:

```text
http://127.0.0.1:5000
```

Se a porta `5000` estiver ocupada, o sistema escolhe automaticamente uma porta livre proxima e mostra a URL correta no terminal.

Para iniciar sem abrir o navegador automaticamente:

```powershell
python app.py --no-browser
```

No Windows, voce tambem pode usar:

```text
run_local.bat
```

## Como gerar o executavel

No Windows:

```powershell
python -m PyInstaller --noconfirm NexaFlowConverter.spec
```

Ou execute:

```text
build_exe.bat
```

O executavel sera gerado em:

```text
dist/NexaFlowConverter/NexaFlowConverter.exe
```

Ao executar o `.exe`, o sistema cria automaticamente as pastas `uploads`, `outputs` e o banco `nexaflow_history.db` ao lado do executavel.

O build usa `NexaFlowConverter.spec` e exclui dependencias graficas desnecessarias, como Tkinter, para evitar erro de `_tcl_data` no executavel.

## Observacoes importantes

- `DOCX -> PDF` com `docx2pdf` depende do Microsoft Word instalado no Windows/macOS.
- `PDF -> DOCX` usa `pdf2docx` e funciona melhor com PDFs digitais. PDFs escaneados podem exigir OCR, que nao esta incluso nesta versao.
- Para distribuir para clientes, gere o `.exe` em uma maquina limpa de testes e valide as conversoes desejadas antes de entregar.

## Estrutura

```text
project/
├── app.py
├── requirements.txt
├── README.md
├── run_local.bat
├── build_exe.bat
├── NexaFlowConverter.spec
├── templates/
│   ├── base.html
│   ├── index.html
│   ├── result.html
│   └── history.html
├── static/
│   ├── css/
│   │   └── styles.css
│   └── js/
│       └── app.js
├── uploads/
│   └── .gitkeep
└── outputs/
    └── .gitkeep
```
