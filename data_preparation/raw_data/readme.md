# Raw Data Directory

This directory contains the original, unprocessed datasets used in the Berlin City Recommendation System prototype project.

## Project Overview

This data collection was created as part of a collaborative project to develop a prototype recommendation system for Berlin city. The project involved systematic data gathering from various open sources, followed by processing, population into a unified database, and subsequent use in building the recommendation system prototype.

## Data Ownership

**Data Owner**: Weebet  
**Repository**: [layered-populate-data-pool-da](https://github.com/webeet-io/layered-populate-data-pool-da)  
**ERD Schema**: [Database Schema Diagram](https://lucid.app/lucidchart/136abd83-b883-43f1-a957-110f5ba18ca7/edit?invitationId=inv_aa66297e-15c3-444c-b8b2-5496c4a9c1c8&page=0_0#)

*Note: This data was created as part of a collaborative project involving our team and Weebet.*

## Database Schema

The data structure follows a comprehensive Entity-Relationship Diagram (ERD) that includes the following main entity groups:

### Administrative & Geographic Data
- **districts** - Administrative districts with geometry data
- **neighborhoods** - Berlin neighborhood boundaries and information
- **regional_statistics** - District-level statistical data including population density, area, and living space metrics

### Demographics & Population
- **districts_pop_stat** - Comprehensive population statistics by district (age groups, gender, marital status, religion)

### Transportation Infrastructure
- **ubahn** - U-Bahn (subway) stations with locations and line information
- **bus_tram_stops** - Bus and tram stops throughout Berlin

### Housing & Real Estate
- **rent_stats_per_neighborhood** - Rental statistics including median and mean rent per square meter
- **long_term_listings** - Long-term rental property listings with detailed information
- **short_time_listings** - Short-term accommodation listings
- **land_prices** - Standard land values and usage types by district
- **milieuschutz_protection_zones** - Tenant protection zones with legal framework

### Education & Childcare
- **schools** - Comprehensive school data including enrollment, staff, and performance metrics
- **universities** - Higher education institutions with rankings and enrollment data
- **kindergartens** - Childcare facilities with capacity and location information

### Healthcare
- **hospitals** - Hospital facilities with capacity and case volume data
- **dental_offices** - Dental practice locations and contact information

### Recreation & Amenities
- **parks** - Public parks with area measurements and location data
- **playgrounds** - Children's playground facilities
- **pools** - Swimming facilities including seasonal availability
- **venues** - Restaurants, bars, and entertainment venues with cuisine and accessibility information

### Financial Services
- **banks** - Banking facilities including ATM availability and accessibility features

### Safety & Security
- **crime_statistics** - Crime data by type, frequency, and severity across districts

## Data Collection Methodology

The raw data was collected using various methods from open data sources, including:
- Public APIs and datasets
- Open government data portals
- Geographic information systems
- Transportation authority databases
- Points of interest databases

## Data Processing Pipeline

1. **Collection Phase**: Raw data gathering from multiple open sources
2. **Processing Phase**: Data cleaning, standardization, and validation
3. **Population Phase**: Integration into unified database structure
4. **Application Phase**: Utilization in recommendation system prototype

## File Structure

The raw data files are organized according to the database schema entities shown in the ERD. Each dataset corresponds to specific tables and relationships defined in the data model.

## Usage Notes

- All data originates from open, publicly available sources
- Data was collected specifically for the Berlin city recommendation system prototype
- Processing scripts and transformation logic are available in the main repository
- Refer to the main repository documentation for detailed data processing workflows

## Schema Relationships

The data follows a relational model with key relationships between:
- Geographic zones and demographic data
- Transportation networks and points of interest
- Venue information and location data
- Administrative boundaries and population statistics

For detailed schema information and relationships, please refer to the ERD diagram in the main repository documentation.

## Contact

For questions about data structure, processing, or usage, please refer to the main repository or contact the project maintainers.

---
*This dataset is part of the Berlin City Recommendation System prototype project.*
