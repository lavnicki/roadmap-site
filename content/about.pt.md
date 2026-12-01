Este site é um pequeno pipeline de dados agendado: lê uma planilha privada do Google, valida os dados, mantém só o que está marcado como público e publica uma página estática em inglês e português.

- **Allowlist:** nada é publicado sem que a linha na planilha esteja marcada para publicação.
- **Leak scanner testado:** antes do deploy, cada página é varrida em busca de termos proibidos, textos com cara de segredo, dados pessoais e scripts. Uma suíte rotulada de {leak_cases} casos mede o scanner com {leak_precision} de precisão e {leak_recall} de recall.
- **Deploy fail-closed:** qualquer checagem que falha para a execução antes do deploy, e a versão anterior continua no ar.
- **Infraestrutura:** GitHub Actions e GitHub Pages, com o lado do Google Cloud em Terraform; cada afirmação abaixo aponta para o seu arquivo.

O código foi escrito com agentes de IA; eu escrevi a especificação e o desenho e revisei cada mudança.
