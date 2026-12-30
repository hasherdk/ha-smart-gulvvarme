Smart Gulvvarme is currently marketed exclusively in Denmark, so this guide is written in Danish.
**[Read the English guide](README.en.md)**

# Smart Gulvvarme til Home Assistant

Med denne integration kan du følge temperatur, luftfugtighed,
batteriniveau og ventilens åbningstid i hvert rum. Du kan også se, om
gatewayen er online. Med rumstyring kan du ændre den ønskede
temperatur, vælge komfortniveau og styre ventilen manuelt.

Dette er en uofficiel integration, som hverken er udviklet eller vedligeholdt
af Smart Gulvvarme. Projektet har ingen tilknytning til virksomheden.
Logoet bruges med tilladelse fra Smart Gulvvarme.

Har du spørgsmål, problemer eller forslag til Home Assistant-integrationen,
så kontakt mig via [GitHub Issues](https://github.com/hasherdk/ha-smart-gulvvarme/issues).
Smart Gulvvarme yder ikke support på integrationen.

<!-- ha-marketplace:exclude-start -->

## Installer via Marketplace

Du skal bruge Home Assistant 2026.12.1 eller nyere.

[![Åbn Smart Gulvvarme i Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=hasherdk&repository=ha-smart-gulvvarme&category=integration)

1. Klik på knappen, og åbn din Home Assistant. Forbind GitHub, hvis du bliver bedt om det.
2. Bekræft, at du vil tilføje **hasherdk/ha-smart-gulvvarme**, hvis Marketplace spørger.
3. Tjek versionen, vælg **Installer**, og genstart Home Assistant.

Hvis knappen ikke virker, skal du gå til **Indstillinger → Marketplace → Tilføj fra link**,
indsætte adressen nedenfor og vælge **Tilføj**. Fortsæt derefter fra trin 3.

```text
https://github.com/hasherdk/ha-smart-gulvvarme
```

<!-- ha-marketplace:exclude-end -->

## Tilføj en bygning

1. [Opret en API-nøgle hos Smart Gulvvarme](https://www.smart-gulvvarme.dk/min-konto/noegler).
   Giv den navnet **Home Assistant**, og brug den kun til integrationen.
   Vælg **Kun læse** for at følge målingerne eller **Læse og ændre** for også at kunne styre varmen.
2. Gå til **Indstillinger → Enheder og tjenester → Tilføj integration** i Home Assistant.
   Søg efter **Smart Gulvvarme**, og indsæt nøglen. Hold nøglen og dine sikkerhedskopier private.
3. **Aktivér rumstyring** er markeret som standard på siden med API-nøglen.
   Rumstyring kræver **Læse og ændre**. Fjern fluebenet, hvis du har valgt **Kun læse**.
4. Vælg bygningen. Har nøglen kun adgang til én bygning, vælger Home Assistant den automatisk.
   Gentag opsætningen for hver ekstra bygning.

Åbn et rum for at se målingerne. De opdateres hvert minut.

## Rumstyring

Du kan slå rumstyring til eller fra under **Konfigurer** ved bygningen.
Opdateringer og nøgleskift ændrer ikke dit valg.

Åbn rummets termostat for at vælge temperatur og komfortniveau. Komfortniveauet
bestemmer, hvor varmt gulvet holdes, når rummet har nået den ønskede temperatur.

| Kontrolelementer og sensorer | Termostat og komfortniveau |
| --- | --- |
| ![Stue – Kontrolelementer og sensorer](docs/images/stue.jpg) | ![Stue – Termostat og komfortniveau](docs/images/thermostat.jpg) |

### Manuel overstyring

Vælg en hel procent fra 0 til 100 under **Manuel åbningsandel**, før du slår
**Manuel overstyring** til. Du kan vælge procenten under automatisk drift.
Når overstyringen er slået til, træder ændringer i kraft med det samme.

**En aktiv overstyring på 0 % stopper varmen i rummet.** Overstyringen udløber
ikke af sig selv. Under automatisk drift kan ventilen godt være lukket, selv
om varmen er slået til.

En ukendt åbningsandel betyder, at Smart Gulvvarme ikke har
oplyst en værdi. Hvis selve kontakten viser *Ukendt*, må du vente med at
ændre procenten, til kontakten viser sin status igen.

Slå **Manuel overstyring** fra for at vende tilbage til automatisk drift og
beholde den valgte procent. Du kan også slå overstyringen fra, når procenten
er ukendt. Vælger du **Varme** på termostaten, kan Smart Gulvvarme slette
dit valg, selv under automatisk drift. I begge tilfælde kan varmen gå i gang
med det samme. Du kan altid slukke for varmen på termostaten uden først at
vælge en procent.

[Fejlfinding, opdateringer og betatest (på engelsk)](docs/usage.md)
