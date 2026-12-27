# Fábrica de Software com Agentes

*Repositório público, com a documentação em português.*

## Problema

Um agente de IA escreve uma funcionalidade em minutos, mas também escreve testes que passam sem ela, deixa dados vazarem em logs e não percebe condições de corrida. Revisar tudo à mão faz de mim o gargalo; não revisar é pior. Eu queria um processo em que os agentes fazem o trabalho e a evidência, não a palavra do próprio agente, decide o que entra.

## Arquitetura

- **Papéis:** o construtor trabalha em uma tarefa por vez, no próprio git worktree. O revisor lê o pull request em uma sessão nova, com outra ferramenta ou outro modelo, e só aponta problemas. Prompts, checklists e critérios ficam no repositório, então trocar a ferramenta de um papel não muda o processo.
- **Gates:** testes, lint e tipos; testes de contrato só com dados fictícios; parecer aprovado no commit exato; limite de tamanho do pull request; deploy com smoke test antes de receber tráfego; e um teto de ciclos de revisão e de uso. Se o último ciclo não aprova, a tarefa para e é especificada de novo.
- **Níveis de autonomia:** no nível 0 eu reviso e faço o merge, no nível 1 um agente revisa, e no nível 2 o merge é delegado: um pull request entra sem mim só depois que uma verificação de merge confirma todos os gates verdes no último commit. Subir de nível é decisão minha e fica registrada.
- **Ferramentas compartilhadas:** uma CLI pequena em Python e composite actions do GitHub, que cada produto fixa por versão.
- **Ciclo de aprendizado:** todo achado de revisão vai para um registro. Tipos recorrentes viram item de checklist ou verificação automática.

## Como foi construído

A fábrica segue o próprio processo: primeiro as specs, depois um design com {factory_adrs} ADRs, depois as tarefas e só então o código. O App de Finanças Pessoais, também neste site, é o primeiro produto construído com ela.

## Stack

Python, GitHub Actions, GitHub CLI, Claude Code, Codex, Orca, pytest.

## Resultados

- **{factory_findings} achados de revisão** registrados no primeiro mês, {factory_blockers} deles graves o bastante para impedir um merge.
- **{factory_tests} testes automatizados** para os gates e a CLI.
- **O que a revisão não pegou:** comportamento da plataforma. Uma configuração de identidade na nuvem, um caminho de URL reservado e uma política de segurança do navegador passaram pela revisão e só falharam num deploy de verdade. A lição foi fazer deploy cedo.
- **Limite conhecido:** o revisor assina o próprio parecer. Isso é aceitável com um dono só, e o histórico fica auditável em cada pull request.
