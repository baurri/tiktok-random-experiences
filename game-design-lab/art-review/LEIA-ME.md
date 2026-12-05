# Revisão de arte: 02/12/2026

Tudo aqui é proposta para você revisar. Nada foi colocado no jogo: `public/` e o código não foram tocados, e nada foi commitado. As imagens foram geradas no Nano Banana 2 (`tools/nano.py`, 1K). As tentativas brutas ficam em `game-prototype/art-gen/review/` (fora do git) e o texto de cada pedido em `prompts/`.

## 1. Peças redondas de quiabo (níveis 0 a 5)

A análise está em `1-pecas-redondas/analise.md`: por que a fatia vira estrela-do-mar e o que faz uma peça redonda parecer quiabo.

| Imagem | O que mostra | Decisão |
|---|---|---|
| `comparacao-na-panela.png` | A mesma pilha, em tamanho real, com as peças de hoje e com as 3 opções | **Qual opção seguir?** Recomendo a A |
| `opcao-A-ficha.png` | **A:** o quiabo verde dentro de uma ficha da cor do nível | Aprovar a A? |
| `opcao-A-aro-ou-bolha.png` | A ficha com aro e a bolha lisa, lado a lado | Aro ou bolha? |
| `opcao-B-jardineira.png` | **B:** bolinha de quiabo verde com jardineira da cor do nível | Alternativa com mais personagem |
| `opcao-C-enroladinho.png` | **C:** a vagem enrolada, pintada da cor do nível | Alternativa (não recomendo) |
| `testes-descartados.png` | O que cada forma testada parece de longe | Só para consulta |
| `folhas-geradas/`, `recortes-opcao-A/` | As folhas originais com fundo branco e as 6 peças da A recortadas (PNG transparente) | Só para consulta |

Cada prancha mostra:

- as 6 peças, da menor para a maior;
- as mesmas peças em tamanho real;
- a escada a 44 px, junto com as especiais;
- uma montagem na panela.

**Recomendação: a A.**

- É a única que parece quiabo até a 42 px.
- É um círculo perfeito.
- A cor ocupa a peça inteira.
- Mantém as cores de hoje, então partículas e emojis do cartão continuam combinando.

## 2. Especiais com as duas perninhas (peças 6, 7 e 8)

| Imagem | O que mostra | Decisão |
|---|---|---|
| `2-especiais-duas-pernas/especiais-duas-pernas.png` | Hoje × nova, em tamanho grande e em tamanho real, e na panela | **Aprovar as novas?** |
| `folha-gerada.png`, `recortes/` | A folha original e as 3 peças recortadas | Só para consulta |

- **O que muda:** os três ficaram redondos, com duas perninhas curtas e os dois mocassins de fivela dourada bem à mostra.
- **O custo:** os sapatos ocupam a parte de baixo do círculo, então o corpo ficou uns 15% menor que o de hoje dentro da peça. A bola também passa a "pisar" no chão, em vez de ser só uma bola.
- **Testes que não funcionaram:**
  - acrescentar o segundo pé no desenho de hoje: ficava com as pernas compridas;
  - "sentado com os dois joelhos para cima": continuava com uma perna só.

## 3. Skins do dia

- **Os 10 temas:** `3-skins/temas.md`, cada um com cena, roupa das especiais e paleta, além das regras para a skin não atrapalhar o jogo.
- **As amostras:** `skins-3-amostras.jpg` junta as três (Restaurante Chique, Piquenique no Parque, Natal Tropical), e `amostra-*.png` traz cada uma inteira.
- **Decisão:** gostou da ideia? Quais temas entram primeiro?
- **Atenção:** as amostras são de clima, não de peça final. As especiais aparecem pequenas, e no Restaurante os sapatos do Mini Quiabo nem aparecem.

## 4. Fotos para TikTok e Instagram

- **Os arquivos para o robô do Telegram** já estão em `data/social/`, na ordem de postagem: `01.png` + `01.json` (`{"caption": "..."}`) até `10.png` + `10.json`, em 1080×1350.
- **As cópias para revisão** estão em `4-social/`:
  - `00_ordem-de-postagem.jpg`: as 10 fotos numa folha só;
  - `01_pelada.png` … `10_natal.png`: cada foto;
  - `legendas.md`: as 10 legendas.

| # | Situação |
|---|---|
| 01 | Pelada de rua com gol de chinelo |
| 02 | Pingado e pão na chapa na padaria |
| 03 | Praia de mocassim com meia, água de coco |
| 04 | Pegando brigadeiro antes do parabéns |
| 05 | Pastel e caldo de cana na feira |
| 06 | Projeto verão na academia da praça |
| 07 | Pipa na laje ao pôr do sol |
| 08 | Jogando a Panela no sofá (a galera espiando) |
| 09 | Roda de samba no bar da esquina |
| 10 | Natal no calor, com ventilador |

**Decisões:**

- **A ordem e as legendas estão boas?** Se quiser trocar algo, é só renomear os pares `NN.png` e `NN.json` em `data/social/`.
- **A foto 10 é de Natal.** Ela está por último; se as postagens forem diárias a partir de hoje, ela cai perto de 11/12.
- **Na 04,** ao fundo, aparece uma turma de quiabos coloridos fora de foco. Não é ninguém real, mas não foi pedido.
- **Na 08 e na 09** houve uma correção feita por edição de imagem: um logotipo nas costas do celular e, no bar, uma placa com rabiscos e uma garrafa com rótulo.

**Fotos de perfil:**

- `avatar-1-rosto.png`: o rosto, com fundo amarelo;
- `avatar-2-peca.png`: a peça do jogo, com fundo roxo;
- `avatares-teste-circulo.png`: as duas já cortadas em círculo, de 280 px a 40 px.

**Decisão:** qual das duas? Minha sugestão é a 1 para o perfil do personagem e a 2 para o perfil do jogo.

## 7. Sapatos de marca: Rei Jiló Tamancão e Maxixe Pantufa (04/12/2026)

Cada personagem usa sempre o mesmo par de sapatos, em qualquer tema. Desta vez a arte **já foi colocada no jogo** (`public/`), mas nada foi commitado.

- **Rei Jiló Tamancão:** tamancos de madeira clara, sola grossa, tira larga de couro vermelho com tachinhas e um botão dourado no meio, calcanhar aberto. Estão nas 3 tiras do Jiló padrão e nos 10 temas (no Espaço, as botas brancas deram lugar aos tamancos).
- **Maxixe Pantufa:** pantufas cor-de-rosa fofinhas com punho branco. Estão na ficha vermelha (`merge/piece_09.png`) e na tira `frames/maxixe2_actions` (o maxixe que voa de volta quando estoura).
- **Como foi feito:** uma folha de referência de cada sapato (`game-prototype/art-gen/shoes/refs/`) foi enviada em todas as edições, para o par sair igual em todos os temas. As folhas antigas e os PNG de antes estão guardados em `game-prototype/art-gen/shoes/orig/` e `art-gen/theme-chars/sheets-pre-shoes/` (fora do git).
- **Diferenças que dá para ver:** com a sola, o Jiló fica uns 10 px mais alto no aro. Na ficha, o maxixe ficou um pouco menor para caber as pantufas.
- **Ainda não feito:** as tiras `maxixe2_walk_front` e `maxixe2_walk_side`, que a Panela não usa.
