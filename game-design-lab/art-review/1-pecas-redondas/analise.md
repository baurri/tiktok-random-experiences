# Peças redondas de quiabo: análise

Pedido: peças redondas de quiabo para os níveis 0 a 5, que não pareçam estrelas-do-mar e possam substituir as fatias coloridas de hoje.

## Por que a fatia vira estrela-do-mar

- **O corte do quiabo é uma estrela de 5 pontas com uma semente em cada ponta.** Essa simetria de 5 é a marca da estrela-do-mar e da estrela de desenho animado. O olho lê "estrela" antes de "quiabo".
- **A fatia só lembra quiabo quando o quiabo está do lado:** verde, na tábua, junto da vagem. Num disco, sozinha, ela perde esse contexto.
- **As cores pioram:** amarelo, laranja, rosa, roxo e turquesa tiram o único sinal de quiabo que sobrava (o verde). E laranja, rosa e roxo são justamente as cores de estrela-do-mar de verdade.
- **O rosto fica no centro e as sementes nas pontas,** como as bolinhas de uma estrela-do-mar. No tamanho do jogo (42 a 64 px) as sementes viram pontinhos e só sobra a estrela.
- **A escada quebra no meio:** são 6 estrelas e depois, de repente, 3 quiabos. Nada liga as peças pequenas ao Mini Quiabo.

## O que faz uma peça redonda parecer quiabo

Do sinal mais forte para o mais fraco, com o que os testes mostraram (`testes-descartados.png`):

1. **A vagem inteira:** corpo comprido, cabinho creme cortado numa ponta e ponta fina na outra. É o sinal mais forte, e é o mesmo "toco" creme da cabeça do Quiabo Mocassim. Uma bola com gomos mas sem essa silhueta vira outra coisa: melancia, abóbora, cebola, bola de Natal.
2. **O verde-quiabo com gomos em dois tons** (verde-limão e verde-escuro), que é a cor da marca. Pintar o corpo do quiabo muda a espécie:
   - amarelo vira cebola ou alho;
   - roxo vira cebola roxa ou figo;
   - rosa vira rabanete.

   Por isso **o quiabo fica verde, e a cor do nível vai para outro lugar** (a ficha, a roupa).
3. **Gomos (listras ao comprido):** ajudam quando acompanham a vagem. Numa bola, lembram melancia ou abóbora.
4. **Cálice com folhinhas:** atrapalha, porque vira tomate, caqui ou berinjela. O colarinho liso do personagem funciona melhor.
5. **Penugem e sementes:** não aparecem a 42 px, e as sementes trazem a fatia (a estrela) de volta. Melhor deixar de fora.
6. **O rosto:** separa os níveis de perto. Mas a 42–64 px quem separa é a cor e o tamanho, então a cor do nível precisa ocupar muita área da peça.

## Três jeitos de pôr uma coisa comprida num círculo

A vagem é comprida e a física pede um círculo. Testei os três jeitos possíveis, e cada um virou uma folha:

| | **A: Ficha** (guardar a vagem num círculo) | **B: Jardineira** (achatar a vagem em bola) | **C: Enroladinho** (enrolar a vagem) |
|---|---|---|---|
| Parece quiabo? | Sim, em qualquer tamanho | De perto sim (é da família do Mini Quiabo); de longe é uma bolinha verde | Pouco: lembra bala ou caracol |
| A cor do nível no tamanho do jogo | Ótima: a peça toda | Média: só a metade de baixo, e o nível 0 é todo verde | Ótima |
| Círculo para a física | Perfeito | Bom, mas o cabinho ocupa uns 10% e o corpo fica menor que o círculo | Bom |
| Personalidade e ligação com as peças 6–8 | Média | Alta | Média |
| Risco | Parecer botão ou moeda | A panela fica "verde demais" | Não parecer quiabo |

Todas as folhas usam as mesmas cores de hoje e na mesma ordem: verde, amarelo, laranja, rosa, roxo e turquesa.

## Recomendação: Opção A, Quiabo na ficha

- **É a única que passa em todos os critérios no tamanho real:**
  - parece quiabo até a 42 px, porque a vagem aparece inteira;
  - é um círculo perfeito;
  - a cor do nível ocupa a peça toda, então dá para reconhecer na hora;
  - segue o mesmo estilo de desenho.
- **Não exige mexer no código:**
  - as cores continuam na mesma ordem, então as partículas das fusões (`COLORS` em `potView.ts`) e os emojis do cartão (🟢🟡🟠🔴🟣🔵) continuam combinando;
  - a folha final pode ser recortada pelo mesmo `cut_merge.py`.
- **A escada passa a contar uma história:** o quiabinho verde da ficha vira, na peça 6, o Mini Quiabo de óculos e mocassim.
- **Se aprovar:**
  - escolher entre a ficha com aro e a bolha lisa da prancha (`opcao-A-aro-ou-bolha.png`);
  - deixar a ficha verde do nível 0 um pouco mais clara, para não confundir de relance com o Maxixe, que é verde-escuro;
  - gerar a folha final em 2K para recortar com mais nitidez.
- **Plano B, se quiser mais personagem:** a jardineira, com a roupa subindo até os olhos e o cabinho dentro do círculo.

Nota: os nomes "Fatia Verde", "Fatia Amarela" etc. (`NAMES` em `rules.ts`) deixariam de fazer sentido. Sugestão: "Quiabinho Verde", "Quiabinho Amarelo" etc. É uma mudança de texto no código, e não foi feita.

Nas montagens "na panela", as peças estão desenhadas 8% maiores que o círculo, como o jogo faz (`potView.ts`), e a pilha é a mesma em todas as opções.
