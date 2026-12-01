# Agente de Busca de Vagas

*Repositório privado: esta página resume o projeto.*

## Problema

Procurar vagas em vários sites é repetitivo, e a maioria das vagas não combina com o perfil. Algumas vagas nunca devem receber candidatura, então a busca precisa de regras rígidas, não só de preferências. Um LLM ajuda a ordenar as vagas, mas não dá para confiar nele para a decisão final nem para fazer cumprir essas regras.

## Arquitetura

- **Coleta:** APIs abertas de vagas e as páginas públicas de carreira das empresas que eu aprovo. Novas fontes entram atrás da mesma interface. As vagas são deduplicadas entre as fontes e guardadas em SQLite, com o histórico completo de status.
- **Pipeline de triagem:** toda vaga passa pelas mesmas etapas: um **filtro de empresas determinístico e fail-closed** (qualquer empresa pode ser adicionada a uma blocklist na configuração), filtros de idioma e de trabalho remoto, um **detector de prompt injection** e uma nota do LLM. A triagem só pode bloquear ou ordenar. Ela nunca aprova.
- **Camada de LLM:** provedor plugável, local (Ollama, nada sai da máquina) ou a API do Claude. O modelo só pode *adicionar* restrições. Se ele falhar, a vaga espera revisão em vez de passar.
- **Humano no controle:** só eu aprovo uma vaga. Antes de qualquer envio, o filtro de empresas roda de novo na página aberta, e o formulário só é enviado depois da minha confirmação explícita. O modo de simulação (dry-run) é o padrão.
- **Interfaces:** um app web privado (FastAPI no Cloud Run) para celular e computador, atrás de um login do Google que só deixa entrar a mim e ao worker do meu PC. A CLI e um modo só local continuam existindo.

## Como foi construído

O projeto segue **spec-driven development (SDD)**: toda funcionalidade começa como uma spec (problema, requisitos com critérios de aceite), depois um design com ADRs, depois uma lista de tarefas, e só então o código. O projeto tem {agent_specs} specs e {agent_adrs} ADRs.

## Como roda

- **Onde:** a coleta das fontes abertas roda como um job agendado na nuvem (Cloud Run, disparado pelo Cloud Scheduler), sem chaves, via workload identity, com o estado num bucket privado. Ele só coleta, deduplica e aplica os filtros determinísticos; nunca dá nota e nunca age. O app web e o seu banco SQLite único (num bucket privado, salvo antes de cada resposta) também rodam na nuvem, e o app importa o resultado do coletor passando de novo pelo filtro de empresas. Um worker no meu computador consulta o app e roda o que precisa da máquina: o navegador das candidaturas e a nota do LLM, então o currículo nunca sai dela. Toda nota que o worker envia passa de novo pelo filtro de empresas.
- **Gates antes de qualquer ação externa:** o filtro de empresas fail-closed na coleta, o mesmo filtro de novo na página aberta logo antes do envio, uma verificação de prompt injection e a minha confirmação explícita. O modo de simulação (dry-run) é o padrão, então nada é enviado a menos que eu o desligue naquela execução.
- **Em caso de falha:** uma vaga cujo filtro ou nota falha espera revisão em vez de passar; uma execução na nuvem que falha manda só um aviso curto com a etapa que falhou, nunca o conteúdo das vagas, e a próxima execução agendada começa do zero. Nada é enviado num caminho de erro.

## Stack

Python, Pydantic, Playwright, FastAPI, SQLite, Claude API, Ollama, pytest, Google Cloud (Cloud Run, Cloud Scheduler), Terraform.

## Resultados

- **Evals como testes:** {agent_eval_cases} casos rotulados para nota, elegibilidade, prompt injection, o filtro de empresas e as respostas geradas. Eles permitem comparar modelos e provedores antes de trocar.
- **{agent_tests} testes automatizados.**
- **Controle de custo:** um limite, por busca, de quantas vagas vão para o modelo pago, e relatórios de uso por fonte.
