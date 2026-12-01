# Estante Inteligente — Sistema de Recomendação

Projeto acadêmico individual de Desenvolvimento de um Sistema de Recomendação. A API recomenda livros com base nas preferências de leitura, usando FastAPI, SQLite e Docker.

Repositório: https://github.com/luizpangoni-eng/estante-inteligente

## Dados e modelo

O catálogo inicial (`data/books.csv`) contém 15 obras selecionadas da lista pública [Top 100 do Project Gutenberg](https://www.gutenberg.org/browse/scores/top), consultada em 30/11/2026. Títulos e autores foram normalizados; IDs e etiquetas temáticas em português foram atribuídos para este projeto. Não há avaliações reais nem dados pessoais no catálogo. Novos itens podem ser cadastrados pela API.

Usamos filtragem baseada em conteúdo: cada livro e perfil é um vetor binário sobre as etiquetas (por exemplo, `terror`, `gotico`, `romance`). A similaridade de cosseno é `|P ∩ T| / sqrt(|P| × |T|)`, onde P é o conjunto de preferências e T as etiquetas do livro. O escore varia de 0 a 1; o ranking é decrescente, com desempate pelo identificador. `matched_tags` explica quais interesses coincidem. A ausência de preferências ou de coincidências retorna o catálogo em ordem de ID, com escore zero e estratégia `catalog_fallback`. O modelo não requer treinamento nem histórico de outros usuários. Limitação: não estima afinidades latentes e depende da qualidade das etiquetas.

## Execução com Docker (recomendada)

Pré-requisitos: Docker com Compose v2 e Git.

```sh
git clone https://github.com/luizpangoni-eng/estante-inteligente.git
cd estante-inteligente
docker compose up --build -d
docker compose ps
```

Acesse http://localhost:8000/docs para a documentação Swagger e teste interativo; http://localhost:8000/health verifica a API. Para parar: `docker compose down`. O volume `recommender-data` mantém os dados entre reinicializações. Não use `down -v` se quiser preservar o banco.

## Execução sem Docker

Pré-requisitos: Python 3.12 e Git. Na raiz do projeto, em Linux/macOS:

```sh
sh scripts/install.sh
sh scripts/run.sh
```

Alternativa manual: `python -m venv .venv`, ative o ambiente (`source .venv/bin/activate` ou `.venv\Scripts\activate` no Windows), execute `python -m pip install -r requirements-dev.txt` e `python -m uvicorn app.main:app --port 8000`. O banco local fica em `storage/recommender.db`. A variável `DB_PATH` permite mudar esse caminho.

## Endpoints

| Método | Rota | Função |
|---|---|---|
| GET | `/health` | Verifica disponibilidade |
| GET | `/items` | Lista catálogo |
| POST | `/items` | Cadastra livro |
| POST | `/users` | Cria usuário |
| PUT | `/users/{user_id}/preferences` | Substitui preferências |
| GET | `/users/{user_id}/recommendations?limit=5` | Recomenda livros |

### Teste manual pelo Swagger

1. Em `POST /users`, clique em **Try it out**, envie `{"name":"Ana","preferences":["terror","gotico"]}` e anote o `id` retornado (201).
2. Em `POST /items`, envie `{"title":"Livro de teste","author":"Autor teste","tags":["terror","gotico"]}` (201).
3. Em `GET /users/{user_id}/recommendations`, informe o ID do usuário e `limit=3`. O livro novo deve obter escore 1 e aparecer no topo.
4. Em `PUT /users/{user_id}/preferences`, envie `{"preferences":["romance"]}` (200). Repita as recomendações e confira a mudança no ranking.

Os retornos incluem escore e etiquetas coincidentes. Dados inválidos geram HTTP 422; usuários inexistentes, 404. O limite está entre 1 e 100.

## Testes automatizados

Após instalar as dependências de desenvolvimento, execute `python -m pytest -q` na raiz, com o ambiente virtual ativo. Os testes isolam o banco em arquivos temporários e verificam similaridade, desempate, cold start, Swagger, fluxo completo, erros, atualização de preferências e persistência. Resultado local: 9 testes aprovados em Python 3.12. Dockerfile e Compose foram preparados; a construção do container deve ser executada em ambiente com Docker instalado (não disponível durante a validação local).

## Arquitetura e decisões

- `app/main.py`: API, validação Pydantic e repositório SQLite com parâmetros SQL.
- `app/model.py`: cálculo de similaridade e ordenação independente da API.
- `data/books.csv`: conjunto inicial; carga idempotente no primeiro acesso.
- `tests/`: testes unitários e integração HTTP com TestClient.
- `scripts/`: instalação e execução local.
- `Dockerfile` e `docker-compose.yml`: implantação reproduzível com volume persistente.

SQLite elimina a necessidade de um serviço de banco separado. A API aplica alterações imediatamente, sem retreinamento, e usa o Swagger gerado pelo FastAPI (`/docs`) e esquema OpenAPI (`/openapi.json`). É um protótipo acadêmico local, sem autenticação; não indicado como serviço público de produção sem proteção adicional.
