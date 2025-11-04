# Jack App — Deploy Step 1 (Render + SQLite)

Este pacote te guia para colocar seu app online no Render usando seu SQLite atual **apenas para teste**.
Na Etapa 2 migraremos para banco Postgres (Supabase).

## O que vai precisar
- Conta no GitHub
- Conta no Render.com

## Estrutura sugerida do repositório
```
jack_app/
  ├── main.py                 # seu backend FastAPI (já existe)
  ├── clients.db              # seu banco atual (opcional para Step 1)
  ├── templates/
  │   ├── index.html
  │   ├── client.html
  │   └── ...
  ├── static/
  │   └── style.css
  ├── requirements.txt        # (neste pacote)
  ├── render.yaml             # (neste pacote)
  └── README.md               # (este guia)
```

> ⚠️ Em produção vamos trocar o SQLite por Postgres. Este passo é só para validar que o app sobe online.

## Passo a passo

1) **Monte o repositório**
   - Crie uma pasta local `jack_app`
   - Copie seus arquivos do projeto para dentro dela
   - Coloque **requirements.txt** e **render.yaml** (deste pacote) na raiz
   - (Opcional) Inclua `clients.db` para ter dados iniciais online

2) **Envie para o GitHub**
   ```bash
   git init
   git add .
   git commit -m "deploy: step 1 (render + sqlite)"
   git branch -M main
   git remote add origin https://github.com/<seu-usuario>/jack_app.git
   git push -u origin main
   ```

3) **Crie o serviço no Render**
   - Acesse https://render.com
   - New → **Web Service** → Importar do GitHub → escolha o repositório
   - Render vai detectar `render.yaml` e preencher tudo
   - Confirme o deploy

4) **Teste**
   - Abra a URL gerada (ex: `https://jack-app.onrender.com`)
   - Verifique `/healthz` → deve retornar `{"ok": true}`
   - Teste a home e a página de clientes

## Observações importantes
- O comando de inicialização usa a variável `PORT` do Render:
  ```
  uvicorn main:app --host 0.0.0.0 --port $PORT
  ```
- O seu `main.py` já lê `clients.db` da raiz; se quiser usar um caminho diferente ou um volume,
  defina a variável `JACKAPP_DB` (o código já suporta).
- O filesystem do plano grátis do Render é efêmero em cada rebuild. Para persistência real,
  migraremos para **Supabase** (PostgreSQL) na **Etapa 2**.

## Próximo passo (Etapa 2)
- Migração do SQLite (`clients.db`) para **Supabase (Postgres)**
- Ajustar `main.py` para conectar no Postgres com string de conexão
- Definir variáveis de ambiente seguras no Render
"# jack_app" 
