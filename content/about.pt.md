Este site é, ele mesmo, uma pequena plataforma de dados: um pipeline agendado lê uma planilha privada do Google, valida os dados, mantém só o que está marcado como público e publica uma página estática. O resto desta seção é o que um time de plataforma verificaria antes de confiar nele.

### Menor privilégio

O pipeline lê a planilha por meio de uma service account que não tem nenhum papel no projeto de nuvem e só tem acesso de leitura a essa planilha, e pede apenas os intervalos de que precisa. Não existe chave armazenada: cada execução troca um token OIDC do GitHub por uma credencial de curta duração que o Google só aceita vinda da branch main deste repositório. Identificadores e a lista de termos proibidos ficam em GitHub Secrets. O lado da nuvem é Terraform, com plan em todo pull request e apply só depois que eu aprovo. A contagem de deploys no topo vem do token somente leitura do próprio workflow.

### Gates antes da publicação

Toda execução valida o schema e a qualidade dos dados da planilha (datas, horas, status, referências entre linhas e uma reconciliação com os totais da própria planilha). A aba `Publico` funciona como uma allowlist: nada aparece se a linha não estiver marcada para publicação. Depois, cada página gerada, nas duas línguas, é verificada contra termos proibidos, strings que parecem segredos, dados pessoais, scripts e links para sites não permitidos. Nenhum número do site é digitado à mão: as contagens são placeholders preenchidos a partir das fontes no build, e uma contagem digitada reprova o build.

### Deploy fail-closed e rollback

Qualquer achado em qualquer gate para a execução antes do deploy. A versão anterior continua no ar, o snapshot não é atualizado e o GitHub me avisa da falha, então o site nunca fica atualizado pela metade. Voltar à versão anterior é o resultado padrão de uma execução que falha, não um passo manual.

### Auditoria depois do deploy

Um job independente percorre o site publicado e verifica o repositório e todo o histórico do git todos os dias e depois de cada publicação, com o mesmo verificador. Um vazamento que passasse pelo build apareceria ali.

### Testando o guardrail

O verificador de vazamentos é avaliado como um modelo. Uma suíte rotulada de {leak_cases} casos cobre termos proibidos escondidos com mudança de maiúsculas, caracteres invisíveis, entidades HTML ou tags quebradas, segredos e dados pessoais falsos, SVG inseguro e scripts não permitidos, além de textos limpos que não podem ser sinalizados. O último build mediu {leak_precision} de precisão e {leak_recall} de recall, e o CI exige os dois em 100%. A suíte roda junto com {site_tests} testes automatizados, incluindo canários de ponta a ponta plantados em todas as colunas privadas da planilha.

### Gestão de mudanças

Toda mudança segue o mesmo caminho: critério de aceite, ADR, task, código e teste. Specs, designs com seus ADRs e listas de tasks ficam no repositório, em `specs/`; {tasks_since_launch} tasks foram entregues assim desde o lançamento. As tasks são escritas para serem autossuficientes e marcadas por complexidade, então agentes de código com IA em modelos mais baratos implementam as rotineiras, enquanto o design, o trabalho sensível de segurança e toda revisão ficam com o modelo mais forte.

### Observabilidade

O rodapé mostra quando o site foi publicado pela última vez e quando os dados mudaram. Como uma execução que falha nunca publica, uma data de deploy que para de mudar significa que as execuções estão sendo bloqueadas. Cada execução também grava um resumo do job com contagens de linhas, problemas por regra e avisos.
