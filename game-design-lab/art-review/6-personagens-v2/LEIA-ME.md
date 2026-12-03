# Personagens v2: sem melancia, sem mamona (02/12/2026)

Os testadores viram uma melancia no quiabo redondo e no Rei Jiló, e uma mamona (ou vírus) no Maxixe. Aqui estão as propostas para você escolher. São só pranchas de conceito: nada em `public/` ou no código mudou, e nada foi commitado.

As imagens foram geradas no Nano Banana 2 (`tools/nano.py`, 1K), com os sprites de hoje como referência de estilo:

- **Os pedidos:** um `.txt` por geração, em `../prompts/6-*.txt`.
- **As folhas originais:** em `folhas-geradas/`.
- **Os personagens recortados (PNG transparente):** em `recortes/`.
- **As tentativas brutas e o script das pranchas:** em `game-prototype/art-gen/personagens-v2/`, fora do git.

## As pranchas

| Arquivo | O que mostra | O que escolher |
|---|---|---|
| `01-quiabo-redondo.png` | Hoje × 4 opções (A bola + cálice, B vagem gordinha, C quiabo de verdade na bolha, D bola + pescoço liso), mais a C como Mini Quiabo e Quiabo Mocassim, em pé e na diagonal | **Qual opção?** Recomendo a **C** |
| `02-rei-jilo.png` | Hoje × A (coroa sobre o cálice), B (o cálice é a coroa), C (rei amargo), mais a ideia do jiló maduro (laranja) como fase de raiva | **Qual opção?** Recomendo a **B** |
| `03-maxixe.png` | Hoje × A (clássico), B (gavinha), C (bandido), cada um em pé e como peça da panela; ficha clara × ficha vermelha | **Qual opção e qual ficha?** Recomendo a **A com a ficha vermelha** |
| `04-conteudo-das-bolhas.png` | A mesma panela com 5 conteúdos para as peças 0 a 5: 1 hoje, 2 mocassins, 3 mistura, 4 ciclo de vida, 5 quiabo de mocassim (acessório) | **Qual conteúdo?** Recomendo a **1** (fica como está) ou a **5** |
| `05-tamanho-real.png` | As cenas de hoje e nova, os personagens a ~120 px e a 44 px no claro e no escuro, e as silhuetas e os tons de cinza ao lado de uma melancia e de uma mamona | Só para conferir a leitura |

## Por que essas recomendações

### Quiabo: a C

- **A única que lê "quiabo" na hora:** a vagem continua comprida e afinando até a ponta, e a bolha deixa a peça redonda para a física.
- **As outras fogem da melancia, mas viram outra coisa:**
  - a bola (A) lembra abóbora ou moranga;
  - a vagem gordinha (B) lembra pera ou cabaça;
  - o pescoço liso (D) lembra cabaça ou garrafinha.
- **As duas perninhas:** aparecem em todas, com os dois mocassins lado a lado.
- **A diagonal:** deixa a vagem maior dentro do círculo, mas o passo deixa os pés desencontrados.

### Rei Jiló: a B

- **Uma forma só para as duas ideias:** a coroa nasce do próprio cálice, então a marca do jiló e a do rei são a mesma.
- **A A:** é a que mais se afasta da melancia (quase branca), mas pode lembrar um ovo.

### Maxixe: a A com a ficha vermelha

- **O desenho:** é o mais simples de ler pequeno.
- **A ficha vermelho-escura:** é a única peça dessa cor na panela, então avisa que é o invasor.
- **A máscara da C:** é engraçada, mas some a 44 px.

### Conteúdo das bolhas: a 1 ou a 5

- **A 1:** já funciona.
- **A 5:** é o caminho mais seguro para pôr o mocassim nas peças pequenas, como acessório (o mesmo que a edição da Hello Kitty no Suika fez com o laço).
- **A 2:** deixa a panela marrom e repetida.
- **A 3:** quebra a escada no meio.
- **A 4 (ciclo de vida):** é bonita e conta uma história, mas a semente e o broto ficam parecidos quando pequenos.

## O que ainda não está resolvido

- **A Mini da C:** o gerador sempre põe folhinhas no cálice do quiabo. Com elas, de longe a Mini pode lembrar uma pimenta. Uma tentativa de pescoço liso, como o do herói, também voltou com folhinhas (`6-01c`, fora das pranchas).
- **O traço:** as gerações novas têm o traço um pouco mais fino que os sprites de hoje.
- **A ficha da opção 5:** os sapatinhos ainda encostam na borda de baixo. É preciso subir o quiabo uns pixels antes da versão final.
- **O maxixe novo no fundo claro:** é verde bem claro, então a 44 px fica fraco sobre o creme. No escuro e na ficha vermelha, lê bem.
- **O que falta depois da escolha:** gerar as animações (andar, atacar, rugir) dos escolhidos e a folha final em 2K para recortar. Nada disso foi feito.
