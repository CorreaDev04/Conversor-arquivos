# Checklist de entrega comercial

Use esta lista antes de entregar uma versao para cliente.

1. Crie um ambiente virtual limpo.
2. Rode `pip install -r requirements.txt`.
3. Execute `python app.py --no-browser` e teste `http://127.0.0.1:5000/health`.
4. Teste ao menos uma conversao real para cada formato vendido ao cliente.
5. Gere o executavel com `build_exe.bat`.
6. Execute `dist/NexaFlowConverter/NexaFlowConverter.exe`.
7. Confirme que o navegador abre automaticamente.
8. Confirme que `/support` mostra a pasta de dados e o arquivo de log.
9. Distribua a pasta inteira `dist/NexaFlowConverter`, nao apenas o `.exe`.
10. Se vender `DOCX -> PDF`, confirme que o Microsoft Word esta instalado no computador do cliente.
