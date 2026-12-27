# Contract: interpretación de direcciones

Amplía [002/contracts/query-parser.md](../../002-transporte-parser/contracts/query-parser.md). Todas las
filas de aquella tabla siguen vigentes. Fuente de SC-001, SC-002 y SC-003; se usa en
`tests/unit/test_address_parser.py` y `tests/unit/test_street_types.py`.

## Textos que pasan a ser direcciones

`—` es `None` o vacío. En todas, `street_type` es `None`.

| Texto | `street` | `number` | `municipality` | `postal_code` |
|---|---|---|---|---|
| `Carrer de l'Església 1, Durro` | Carrer de l'Església | 1 | Durro | — |
| `Carrer de l’Església 1, Durro` | Carrer de l’Església | 1 | Durro | — |
| `Durro, Carrer de l'Església 1` | Carrer de l'Església | 1 | Durro | — |
| `Avinguda Paral·lel 10, Barcelona` | Avinguda Paral·lel | 10 | Barcelona | — |
| `Avinguda Paral•lel 10, Barcelona` | Avinguda Paral•lel | 10 | Barcelona | — |
| `Carrer Vila-real 3, Reus` | Carrer Vila-real | 3 | Reus | — |
| `Carretera N-340 15, Vila-seca` | Carretera N-340 | 15 | Vila-seca | — |
| `Carrer Major 10 L'Hospitalet de Llobregat` | Carrer Major | 10 | L'Hospitalet de Llobregat | — |
| `Carrer de l'Olivera 7` | Carrer de l'Olivera | 7 | — | — |
| `Rambla Llibertat 1 B, Girona` | Rambla Llibertat | 1 B | Girona | — |
| `Rambla Llibertat 1B, Girona` | Rambla Llibertat | 1 B | Girona | — |
| `Rambla Llibertat 1b, Girona` | Rambla Llibertat | 1 B | Girona | — |
| `Rambla Llibertat, 1 B, Girona` | Rambla Llibertat | 1 B | Girona | — |
| `Carrer Aragó 50B Barcelona` | Carrer Aragó | 50 B | Barcelona | — |

## Direcciones cuyo código postal se separa

| Texto | `street` | `number` | `municipality` | `postal_code` |
|---|---|---|---|---|
| `Passeig de Gràcia 92, 08008 Barcelona` | Passeig de Gràcia | 92 | Barcelona | 08008 |
| `Passeig de Gràcia 92, 08008, Barcelona` | Passeig de Gràcia | 92 | Barcelona | 08008 |
| `Passeig de Gràcia 92, Barcelona 08008` | Passeig de Gràcia | 92 | Barcelona | 08008 |
| `08008 Barcelona, Passeig de Gràcia 92` | Passeig de Gràcia | 92 | Barcelona | 08008 |
| `Passeig de Gràcia 92 08008 Barcelona` | Passeig de Gràcia | 92 | Barcelona | 08008 |
| `Carrer Aragó 50, 08015` | Carrer Aragó | 50 | — | 08015 |
| `Rambla Llibertat 1 B, 17004 Girona` | Rambla Llibertat | 1 B | Girona | 17004 |

## Direcciones que no cambian

| Texto | `street` | `number` | `municipality` |
|---|---|---|---|
| `Carrer Aragó 50, Barcelona` | Carrer Aragó | 50 | Barcelona |
| `Carrer Aragó 50 a Barcelona` | Carrer Aragó | 50 | a Barcelona |
| `Carrer 11 de Setembre 5, Reus` | Carrer 11 de Setembre | 5 | Reus |
| `Aragó 48-50, Barcelona` | Aragó | 48-50 | Barcelona |
| `Carrer Major s/n, Reus` | Carrer Major | s/n | Reus |
| `L'Hospitalet de Llobregat, Carrer Major 10` | Carrer Major | 10 | L'Hospitalet de Llobregat |
| `Carrer Major 08015` | Carrer Major | 08015 | — |

## Textos que no deben ser direcciones

| Texto | `kind` |
|---|---|
| `Turó de l'Home 1706` | placename |
| `Vila-real 3` | placename |
| `N-II 5` | placename |
| `N-II 5, Girona` | placename |
| `C-17 23, Vic` | placename |
| `C-32 km 10` | road |
| `C-17, 23` | road |
| `Pic de l'Infern, Setcases` | placename |
| `Carrer Major, Reus` | placename |
| `Carrer 1 d'Octubre` | placename |
| `Plaça de l'U d'Octubre de 2017, Girona` | placename |
| `Carrer del Projecte Núm. 9` | placename |
| `Carrer Aragó 50 2n 1a, Barcelona` | placename |

## Texto que se envía al ICGC

| Texto o llamada | `text` enviado |
|---|---|
| `Carrer Aragó 50, Barcelona` | `Carrer Aragó 50, Barcelona` |
| `Rambla Llibertat 1, Girona` | `Rambla Llibertat 1, Girona` |
| `RAMBLA LLIBERTAT 1, GIRONA` | `RAMBLA LLIBERTAT 1, GIRONA` |
| `Rambla 10, Barcelona` | `Rambla 10, Barcelona` |
| `Avda Diagonal 100, Barcelona` | `Avda Diagonal 100, Barcelona` |
| `Cami Ral 5, Mataró` | `Cami Ral 5, Mataró` |
| `Gran Via 123` | `Gran Via 123` |
| `Passeig de Gràcia 92, 08008 Barcelona` | `Passeig de Gràcia 92, Barcelona` |
| `Rambla Llibertat 1B, Girona` | `Rambla Llibertat 1 B, Girona` |
| `C/ Balmes 1, Barcelona` | `C/ Balmes 1, Barcelona` (como hoy) |
| `Barcelona, Diagonal 100` | `Carrer Diagonal 100, Barcelona` (como hoy) |
| `Viladomat 10, Barcelona` | `Carrer Viladomat 10, Barcelona` (como hoy) |
| `find_address("Barcelona", None, "Carrer Aragó", "50")` | `Carrer Aragó 50, Barcelona` |
| `find_address("Barcelona", "Carrer", "Aragó", "50")` | `Carrer Aragó 50, Barcelona` (como hoy) |
| `find_address("Barcelona", "Carrer", "Plaça del Pi", "3")` | `Carrer Plaça del Pi 3, Barcelona` (como hoy) |

## Errores

Sin cambios: `ParsingError` si `text` no es `str`; nunca lanza para un `str`.
