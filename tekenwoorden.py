"""Woorden voor Tekenvijver, zelf gekozen op 'kan je dit tekenen'. Per niveau: 0 makkelijk, 1 gemiddeld, 2 moeilijk.

Achter een streepje staan andere namen die ook goed zijn, zoals gsm|telefoon.
"""
WOORDEN = [[w.strip() for w in blok.replace('\n', ',').split(',') if w.strip()] for blok in ('''
appel, banaan, peer, kers, aardbei, ananas, wortel, paddenstoel|zwam, kaas, brood, ei, pizza, ijsje|ijs|ijshoorntje, taart|gebak, lolly|lekstok
zon, maan, ster, wolk, regenboog, regen, bliksem, sneeuwman|sneeuwpop, berg, eiland, boom, bloem, blad, cactus, vuur|kampvuur
hond, kat|poes, vis, konijn, muis, olifant, giraf|giraffe, slang, slak, spin, vlinder, eend, kip, varken, schaap, leeuw, krab, walvis, schildpad, pinguïn
huis, deur, raam|venster, trap, stoel, tafel, bed, lamp, sleutel, klok, kaars, boek, potlood, schaar, bril, paraplu, emmer, ladder, hamer, tandenborstel
auto, fiets, bus, trein, boot|schip, vliegtuig, raket, tractor, luchtballon, step
hoed, schoen, sok, broek, T-shirt|shirt, handschoen|want, kroon, ring, muts, strik
voet, hand, oog, neus, oor, mond, tand, hart, baard, snor
bal, vlieger, ballon, robot, spook, cadeau|geschenk|pakje, trommel, gitaar, vlag, anker
''', '''
frietjes|frieten|friet|patat|frietzak, wafel, pannenkoek, hamburger, spaghetti, popcorn, stokbrood, watermeloen, boterham, koffie, theepot, croissant, sushi, pindakaas|pindakaaspot, soep
vuurtoren, molen|windmolen, kasteel, kerk, brug, tent, iglo, zwembad, speeltuin, boerderij, ziekenhuis, piramide, fontein, treinstation|station, wolkenkrabber, camping
kangoeroe, inktvis|octopus, haai, zeepaardje, egel, eekhoorn, flamingo, papegaai, kameel, krokodil, dolfijn, uil, vleermuis, ooievaar, kwal, neushoorn, hert, mol
brandweerauto|brandweerwagen, helikopter, duikboot|onderzeeër, vrachtwagen|camion, kinderwagen|buggy, skateboard, zeilboot, ambulance|ziekenwagen, graafmachine|graafkraan, kruiwagen, roeiboot, slee
stofzuiger, wasmachine, magneet, verrekijker, rugzak|boekentas, typemachine, vergrootglas|loep, thermometer, wekker, grasmaaier, zaklamp, waterkoker, gieter, naaimachine, koelkast|frigo, muizenval, hangmat, wereldbol|globe, schatkist, afstandsbediening
piraat, clown, kok, ridder, heks, zeemeermin, astronaut|ruimtevaarder, brandweerman|brandweer, cowboy, dokter|arts, goochelaar|tovenaar, duiker, boer, danseres|ballerina, vampier, mummie, politieagent|agent|politie, kapper
piano, trompet, accordeon, viool, microfoon, voetbaldoel|goal|doel, trampoline, schommel, glijbaan, dobbelsteen, puzzel, zandkasteel, medaille, kegel|bowling|bowlen, kerstboom, vuurwerk, draaimolen|carrousel, reuzenrad
vulkaan, waterval, zonsondergang, regenworm|worm, spinnenweb|web, vogelnest|nest, bijenkorf, voetafdruk, skelet|geraamte, tatoeage
''', '''
file|verkeersopstopping, heimwee, slaapwandelen|slaapwandelaar, verjaardagsfeest|verjaardag, verstoppertje, touwtrekken, picknick, zwaartekracht, evenwicht, jaloers|jaloezie, tijdreis|tijdmachine, stilte, haast, geheim, droom|dromen
buikpijn, kiespijn|tandpijn, hoogtevrees, zeeziek, kippenvel, hoofdpijn, zonnebrand|zonnesteek, spierpijn, niezen|niesbui, snurken|snurker, jeuk, honger, verliefd|verliefdheid, dorst, zenuwachtig
waterschildpad|zeeschildpad, paardenbloem, luipaard|panter, mierenhoop|mierennest, vleesetende plant|venusvliegenvanger, kikkerdril|kikkereitjes, duizendpoot, bidsprinkhaan, vogelverschrikker, stekelvarken
gootsteen, stopcontact, brievenbus, parkeermeter, zebrapad, rotonde, verkeerslicht|stoplicht, nooduitgang, roltrap, wasdraad|waslijn, dakgoot, schoorsteenveger, tunnel, vuilnisbak|vuilbak|prullenbak, wegwijzer
koorddanser|koorddansen, standbeeld, straatmuzikant, buikspreker, detective, fotograaf, imker, postbode, scheidsrechter, tweeling, bruiloft|trouwfeest|huwelijk, babysit|oppas|babysitter, opa|grootvader, buurman|buren, inbreker|dief
boemerang, zandloper, kompas, periscoop, parachute, katapult, flessenpost, ruimteschip|ufo|vliegende schotel, doolhof|labyrint, drijfzand, schaduw, spiegelbeeld|spiegel, echo, aardbeving, orkaan|tornado|wervelwind
boomhut, waterpistool, kussengevecht, polonaise, limbo|limbodans, karaoke, stoelendans, sneeuwballengevecht, bungeejumpen|bungeejump, surfen|surfer, judo|karate, schaken|schaak|schaakbord, yoga, hinkelen, koprol
kaasfondue|fondue, wijnkelder, restjes, ontbijt op bed, barbecue|bbq, broodrooster, afwas|afwassen, recept, dieet
paard van Troje, Eiffeltoren, toren van Pisa, Roodkapje, Assepoester, Atomium, Manneken Pis, Vrijheidsbeeld, Noordpool, Chinese Muur
''')]
