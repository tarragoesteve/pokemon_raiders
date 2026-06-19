# Pokemon Raiders

Pokemon Raiders is a card game for 3 to 6 people.

How to play?
+ Print and cut the cards from [here](./output/cards_printable_a4.pdf)
+ Deal 1 basic medal to each player, if you are only 3 players deal an extra one to each player. This medals are secret, do not reaveal them.
+ Play 5 rounds:
    + At the begining of the round randomize which encounters will be visible and which will be hidden to the players
    + Place 5 encounter in front of the players from the encounter pile, remember some of them will be face down
    + Players face one encounter at a time, secretly bidding to obtain the medal associated to the pokemon or other rewards. Reveal all bids (bids are attacks) at the same time, if there is a tie, randomize the winner.
    + At the end of the round player recover all their basic atacks (from 1 to 5)


How to win:
+ Chose two medal types, those will sum and the rest will substract from your total numbers of points. The first medal of each type has a value of 1, the second 2, the third 3 and so on. So if you finish with 3 ice medals you obtain 6 points (1 + 2 + 3).

Adaptations for 3 players:
+ When dealing the basic medal, deal an extra one to each player
+ Chose three medal types when counting towards your total.

Game content:
+ Encounter deck:
    + 8 single-type pokemons (1 for each medal type). Highest bid adds the pokemon to their colection. In case of tie, randomize the winner
        ![squirtle_card](./output/cards/squirtle.png)
        squirtle
        chikorita
        diglett
        pidgeot
        alakazam
        pinsir
        sudowoodo
        Registeel
    + 28 dual type pokemons (1 for each pair). When you get them, you must choose one of the medals they come with (corresponding to their type)
        ![lugia_card](./output/cards/lugia.png)
        shuckle
        scizor
        butterfree
        lugia
        aerodactyl
        skarmory
        paras
        tropius
        torterra
        celebi
        lileep
        ferroseed
        nincada
        gligar
        baltoy
        onix
        steelix
        dottler
        lunatone
        metagross
        aron
        surskit
        gyarados
        lotad
        quagsire
        slowking
        kabutops
        empoleon
    + 3 weak pokemon, they do not have a medal associated, instead they let you choose between two random discarded pokemons
        ![pikachu_card](./output/cards/pikachu.png)
            fighting 1 --> snorlax
            poison 2 --> togepi
            ice 3 --> dragonite
    + 2 Resistant pokemons, they do not have a medal associated, instead they let you choose between two random discarded pokemons:
            Ninetales --> fire 4
            Jolteon --> electric 5
    + 2 joker pokemons: their medal act like a joker, can be any type
        ![mew_card](./output/cards/mew.png)

        mew
        ditto
    + 2 move tutors
    
        ![move_tutor_card](./output/cards/move_tutor_copy1.png)

        + They teach according to the played atttak:
            + 1: Obtain Flash: Allows to see all the hidden encounters of the rounds, use it outside of bids.
            + 2: Obtain Future Sight: After all attacks are revealed, you can use another attack
            + 3: Obtain Splash: Attack power of 0
            + 4: Obtain Hyperbeam: Attack power of 6 but your next attack will be modified to 2.5 power.
            + 5: Look at the top two pokemons of the discard pile and add one to your collection
+ 8 basic medals, one for each type: water, grass, ground, flying, psychic, bug, rock, steel
+ 6 sets of basics attacks, each containing attacks from 1 to 5:
    + 1 fighting
    + 2 poison
    + 3 ice
    + 4 fire
    + 5 electric
+ 6 copies of each of the 4 TM that can be learned from the move tutors:
    + Flash: Allows to see all the hidden encounters of the rounds, use it outside of bids.
    + Future Sight: After all attacks are revealed, you can use another attack
    + Splash: Attack power of 0
    + Hyperbeam: Attack power of 6 but your next attack will be reduced to power 1.
