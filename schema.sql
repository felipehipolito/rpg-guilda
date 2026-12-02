-- RPG Guilda: estrutura do banco (SQLite), conforme o DER do relatório.

CREATE TABLE IF NOT EXISTS usuario (
    id_usuario INTEGER PRIMARY KEY AUTOINCREMENT,
    nome VARCHAR(100) NOT NULL,
    email VARCHAR(100) UNIQUE NOT NULL,
    senha VARCHAR(255) NOT NULL
);

CREATE TABLE IF NOT EXISTS campanha (
    id_campanha INTEGER PRIMARY KEY AUTOINCREMENT,
    nome VARCHAR(100) NOT NULL,
    descricao TEXT,
    data_criacao DATE DEFAULT CURRENT_DATE,
    id_usuario INTEGER NOT NULL,
    FOREIGN KEY (id_usuario) REFERENCES usuario(id_usuario) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS classe (
    id_classe INTEGER PRIMARY KEY AUTOINCREMENT,
    nome VARCHAR(50) NOT NULL,
    descricao TEXT
);

CREATE TABLE IF NOT EXISTS personagem (
    id_personagem INTEGER PRIMARY KEY AUTOINCREMENT,
    nome VARCHAR(100) NOT NULL,
    nivel INTEGER DEFAULT 1,
    vida INTEGER NOT NULL,
    mana INTEGER NOT NULL,
    id_campanha INTEGER NOT NULL,
    id_classe INTEGER NOT NULL,
    FOREIGN KEY (id_campanha) REFERENCES campanha(id_campanha) ON DELETE CASCADE,
    FOREIGN KEY (id_classe) REFERENCES classe(id_classe)
);

CREATE TABLE IF NOT EXISTS habilidade (
    id_habilidade INTEGER PRIMARY KEY AUTOINCREMENT,
    nome VARCHAR(100) NOT NULL,
    descricao TEXT,
    dano INTEGER DEFAULT 0,
    custo_mana INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS personagem_habilidade (
    id_personagem INTEGER NOT NULL,
    id_habilidade INTEGER NOT NULL,
    PRIMARY KEY (id_personagem, id_habilidade),
    FOREIGN KEY (id_personagem) REFERENCES personagem(id_personagem) ON DELETE CASCADE,
    FOREIGN KEY (id_habilidade) REFERENCES habilidade(id_habilidade) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS item (
    id_item INTEGER PRIMARY KEY AUTOINCREMENT,
    nome VARCHAR(100) NOT NULL,
    descricao TEXT,
    tipo VARCHAR(50)
);

CREATE TABLE IF NOT EXISTS personagem_item (
    id_personagem INTEGER NOT NULL,
    id_item INTEGER NOT NULL,
    quantidade INTEGER NOT NULL DEFAULT 1,
    PRIMARY KEY (id_personagem, id_item),
    FOREIGN KEY (id_personagem) REFERENCES personagem(id_personagem) ON DELETE CASCADE,
    FOREIGN KEY (id_item) REFERENCES item(id_item) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_campanha_usuario ON campanha(id_usuario);
CREATE INDEX IF NOT EXISTS idx_personagem_campanha ON personagem(id_campanha);
