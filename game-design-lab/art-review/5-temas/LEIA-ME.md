# Revisão de arte: os 11 temas (02/12/2026)

Tudo já está no formato que o jogo lê, em `game-prototype/public/themes/<id>/`: `bg.jpg`, `p6.png`, `p7.png`, `p8.png` e `theme.json`. Nada foi commitado e o código não foi tocado. Em `public/merge/` nada mudou.

As imagens foram geradas no Nano Banana 2 (`tools/nano.py`, 1K). As tentativas brutas, os pedidos e os scripts ficam em `game-prototype/art-gen/themes/`, fora do git.

## As pranchas

| Arquivo | O que mostra |
|---|---|
| `00-perninha-na-sombra-antes-depois.png` | As especiais de hoje × as novas, com a segunda perninha na sombra |
| `01-visao-geral-11-temas.png` | Os 11 temas lado a lado, com a panela e as especiais |
| `tema-00-cozinha.png` … `tema-10-natal.png` | Cada tema: a tela do jogo com o fundo, a panela no lugar certo, o placar e a escada de peças, mais as 3 especiais grandes e em tamanho real |

## 1. A segunda perninha na sombra

- **O que mudou:** é o desenho original, sem nenhuma outra mudança. Só entrou o segundo mocassim, logo atrás do primeiro: mais escuro, sem a fivela dourada e quase todo escondido.
- **Como foi feito:** por montagem, sem gerar imagem nova. O mocassim da frente foi copiado, escurecido e deslocado alguns pixels para trás. Fora dessa área, os pixels são idênticos aos de hoje.
- **O Lendário:** nunca teve perna, então continua igual.
- **Onde está:** é a base do tema `cozinha` e de todos os outros temas. As pernas das especiais temáticas são essas mesmas, coladas por cima da roupa. Por isso ficam iguais em todos os temas.

## 2. As especiais de cada tema

- **As roupas:** seguem o `temas.md`.
- **O mocassim:** a cor muda com o tema:
  - verniz vinho no Restaurante;
  - camurça no Piquenique;
  - bicolor no Carnaval;
  - "lunar" claro na Estação Espacial;
  - veludo vermelho no Natal.
- **Ajustes em relação ao `temas.md`:** o cabelo para trás e a cartola saíram, porque não cabiam no quadrado da peça sem diminuir o personagem. Pelo mesmo motivo, o Lendário quase não usa chapéu:
  - Piquenique: lenço xadrez e cesta;
  - Praia: colar de flores com uma pranchinha pendurada;
  - Roça: lenço e cinto de fivela;
  - Pirata: casaco de capitão e baú.
  - O Lendário do Arraiá ficou com chapéu de palha dourado.
- **Atenção, o tamanho:** quando o chapéu passa do círculo, a peça inteira foi reduzida um pouco para caber no quadrado. Isso deixa o corpo até 12% menor que o normal: Mini do Piquenique, do Natal e da Estação Espacial. Nos outros temas, a redução fica abaixo de 4%.

## 3. Os fundos

- **Mesmo layout da cozinha:**
  - parte de cima calma e escura para o placar;
  - meio vazio para a panela;
  - decoração só nas laterais;
  - fogão do tema embaixo da panela.
- **O brilho:** cada fundo foi escurecido até o brilho médio da cozinha de hoje.
- **O fogo:** as chamas azuis do queimador já fazem parte do desenho da panela (`pot.png`), não do fundo. Então todo tema mostra o mesmo queimador azul. O fundo só põe embaixo o fogão do tema:
  - fogão a lenha na Roça e no Arraiá;
  - fogão de tijolo na Praia;
  - console na Estação Espacial;
  - carrinho no Carnaval;
  - fogareiro sobre um caixote no Piquenique.
- **Fogo próprio do tema:** uma fogueira, por exemplo, exigiria uma versão da panela sem o queimador desenhado.
- **O tom da panela (`potTint`):** as pranchas mostram a panela multiplicada pela cor (como o `tint` do Pixi). Isso também tinge o queimador.

## Decisões

1. **A perninha na sombra:** está como você pediu?
2. **Os 10 temas:** algum fundo ou roupa para refazer?
3. **Os nomes e as frases:** estão no `theme.json` de cada pasta. Quer mudar algum?
