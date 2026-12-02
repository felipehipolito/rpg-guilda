// RPG Guilda: ajustes rápidos na ficha e confirmação de exclusões.
(function () {
    "use strict";

    const csrf = document.querySelector('meta[name="csrf-token"]')?.content || "";
    const toast = document.getElementById("toast");
    let temporizador;

    function avisar(mensagem, erro) {
        if (!toast) return;
        toast.textContent = mensagem;
        toast.classList.toggle("erro", !!erro);
        toast.classList.add("mostrar");
        clearTimeout(temporizador);
        temporizador = setTimeout(() => toast.classList.remove("mostrar"), 3200);
    }

    async function enviar(url, corpo) {
        try {
            const resp = await fetch(url, {
                method: "POST",
                headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf },
                body: JSON.stringify(corpo || {}),
            });
            const dados = await resp.json().catch(() => ({}));
            return { ok: resp.ok, dados };
        } catch (e) {
            return { ok: false, dados: { erro: "Sem conexão com o servidor." } };
        }
    }

    function mostrarValor(campo, valor) {
        const el = document.querySelector('[data-valor="' + campo + '"]');
        if (!el) return;
        el.textContent = valor;
        el.classList.remove("pulso");
        void el.offsetWidth; // reinicia a animação
        el.classList.add("pulso");
    }

    document.addEventListener("click", async (ev) => {
        const alvo = ev.target.closest("button");
        if (!alvo) return;

        // Vida, mana e nível
        if (alvo.hasAttribute("data-ajuste")) {
            const { ok, dados } = await enviar(alvo.dataset.url, {
                campo: alvo.dataset.campo, delta: parseInt(alvo.dataset.delta, 10),
            });
            if (ok) mostrarValor(dados.campo, dados.valor);
            else avisar(dados.erro || "Não foi possível salvar.", true);
        }

        // Usar habilidade: gasta a mana
        if (alvo.hasAttribute("data-usar")) {
            const { ok, dados } = await enviar(alvo.dataset.url);
            if (dados.valor !== undefined) mostrarValor("mana", dados.valor);
            if (ok) avisar(dados.mensagem + (dados.dano ? " Dano: " + dados.dano + "." : ""));
            else avisar(dados.erro || "Não foi possível usar.", true);
        }

        // Quantidade de itens
        if (alvo.hasAttribute("data-item")) {
            const { ok, dados } = await enviar(alvo.dataset.url, { delta: parseInt(alvo.dataset.delta, 10) });
            if (!ok) return avisar(dados.erro || "Não foi possível salvar.", true);
            const linha = alvo.closest("[data-linha-item]");
            if (dados.valor <= 0) {
                const lista = linha.parentElement;
                linha.remove();
                if (!lista.children.length) location.reload();
            } else {
                linha.querySelector("[data-qtd]").textContent = dados.valor;
            }
        }
    });

    // Confirmação antes de excluir/remover
    document.addEventListener("submit", (ev) => {
        const msg = ev.target.dataset?.confirm;
        if (msg && !window.confirm(msg)) ev.preventDefault();
    });
})();
