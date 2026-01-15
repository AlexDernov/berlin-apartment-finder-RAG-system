
# Personas & Data Layers

## Goal
Identify representative user personas and determine which database tables are most relevant for each persona.   
The objective is to support **analytical rankings at the district level**, grouping personas into clear
*macro-segments* to ensure distinct analytical use cases.

## Personas Mapping Table

| Macro-Segment | Persona | Description | Key Needs | High Relevance Tables | Medium Relevance Tables | Low Relevance Tables |
|:--|:--|:--|:--|:--|:--|:--|
| Residents | Students | University students living in Berlin | Affordability, mobility, proximity to education & leisure | universities, rent_stats_per_neighborhood | ubahn, bus_tram_stops, venues | libraries, social_clubs_activities |
| Residents | Families | Families with children | Safety, education, childcare availability, green areas | schools, kindergartens, parks | crime_statistics, hospitals | libraries, pools |
| Residents | Young Professionals | Early-career professionals | Rental market, commute efficiency, lifestyle amenities | long_term_listings, rent_stats_per_neighborhood | ubahn, venues | museums, libraries |
| Residents | Seniors | Older residents | Healthcare access, safety, accessibility | hospitals, pharmacies, crime_statistics | parks, ubahn | libraries, social_clubs_activities |
| Residents | Low-income Residents | Residents with limited disposable income | Housing affordability, access to public services | rent_stats_per_neighborhood, Government_offices | libraries, ubahn | parks, social_clubs_activities |
| Residents | Remote Workers | People working remotely | Quiet living areas, amenities, connectivity | long_term_listings, libraries | venues, parks | museums, galleries |
| Residents | Parents-to-be | Couples planning for children | Childcare availability, healthcare access, safety | kindergartens, hospitals | parks, crime_statistics | libraries, pools |
| Residents | Pet Owners | Residents with pets | Access to veterinary services and green areas | vet_clinics, parks | neighborhoods, ubahn | museums, libraries |
| Economic Actors | Business Professionals | Business-oriented professionals operating in Berlin | Economic hubs, infrastructure, connectivity | exhibition_centers, venues | ubahn, parking_spaces | parks, libraries |
| Economic Actors | Real Estate Investors | Investors evaluating residential and mixed-use assets | Rent potential, land value, regulation | land_prices, rent_stats_per_neighborhood | milieuschutz_protection_zones | parks, schools |
| Economic Actors | Small Business Owners | Local retail and service business owners | Foot traffic, accessibility, competition density | venues, parking_spaces | ubahn, bus_tram_stops | parks, museums |
| Visitors | Tourists | Short-term visitors | Attractions density and accessibility | museums, galleries, public_artworks | ubahn, bus_tram_stops | parks, libraries |
| Visitors | Backpackers | Budget-oriented short-term visitors | Low-cost stays, nightlife, transport | short_term_listings, venues | ubahn, bus_tram_stops | parks, libraries |
| Public Sector | Urban Planners | Public-sector planners and analysts | Infrastructure balance, land use, population density | regional_statistics, land_prices | districts, neighborhoods | venues, museums |
| International | Expats | International residents relocating to Berlin | Housing, administration, integration, safety | Government_offices, long_term_listings | schools, crime_statistics | social_clubs_activities |
| International | Expat Executives | Senior international professionals | Premium housing, security, education | schools, crime_statistics | long_term_listings, hospitals | parks, libraries |
| International | Diplomats & International Missions | Diplomats and international organization staff | Security, proximity to government institutions | Government_offices, crime_statistics | ubahn, hospitals | parks, museums |

## Notes
- All tables referenced are explicitly defined in the *Layered DB – Berlin Data Source table info* documentation.   
https://github.com/webeet-io/layered-populate-data-pool-da/wiki/Layered-DB-:-Berlin-Data-Source-table-info#districts_pop_stat
- Macro-segments help ensure **distinct district-level ranking perspectives**.
- Relevance levels reflect analytical usefulness, not individual preferences.
