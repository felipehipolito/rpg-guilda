# RPG Guilda

Sistema web para gerenciar campanhas e fichas de personagens de RPG.
Feito com **Flask**, **SQLite**, HTML, CSS e um pouco de JavaScript.

## Como rodar

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Abra http://127.0.0.1:5000. O banco (`database.db`) é criado sozinho na primeira
execução, a partir do `schema.sql`, já com algumas classes, habilidades e itens de exemplo.

Para recomeçar do zero, apague o `database.db` e rode de novo.

## Requisitos do relatório

| Requisito | Onde |
|---|---|
| RF01 Cadastrar usuário | `/cadastro` |
| RF02 Login | `/login` (senha guardada com hash) |
| RF03 Campanhas | `/campanhas` (criar, editar, excluir) |
| RF04 Classes | `/catalogo/classes` |
| RF05 Personagem | `/personagens/novo` (vinculado a campanha e classe) |
| RF06 Habilidades | `/catalogo/habilidades` |
| RF07 Associar habilidade | ficha do personagem, "Adicionar habilidades" |
| RF08 Itens | `/catalogo/itens` |
| RF09 Inventário | ficha do personagem, "Guardar item", `+`/`−` e remover |
| RF10 Ficha | `/personagens/<id>` |
| RF11 Editar personagem | `/personagens/<id>/editar` e botões rápidos na ficha |
| RF12 Excluir personagem | botão "Excluir" na ficha |

## Estrutura

```
app.py          rotas e regras
schema.sql      DDL do banco (igual ao DER do relatório)
templates/      páginas HTML (Jinja)
static/         style.css e app.js
```

## Observações

- Cada usuário só enxerga as próprias campanhas e os personagens delas. Quem cria
  a campanha é o mestre dela.
- Classes, habilidades e itens são um catálogo compartilhado entre todos os usuários.
- Todo formulário tem proteção CSRF. Em produção, defina `SECRET_KEY` no ambiente.
