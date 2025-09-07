# Million-Player NFL Eliminator Portfolio Strategy

## Project Overview

Optimize a 150-entry portfolio (6 players × 25 entries each) for a public NFL eliminator pool with up to 1 million participants competing for a $25,000 prize. The massive scale fundamentally changes optimal strategy from small pools.

**Pool Characteristics:**
- Up to 1,000,000 participants
- $25,000 prize pool
- 150 coordinated entries across 6 teammates
- 18-week NFL season survival format

## Strategic Framework Shift

### Key Differences from Small Pools

**Million-Player Pool Dynamics:**
- Pool will almost certainly last full 18 weeks + potential tiebreakers
- Extremely popular picks (30%+ ownership) create massive elimination events
- Contrarian value is amplified - one upset can eliminate 200,000+ entries
- Future value preservation is CRITICAL - must plan entire 18-week path
- Late-season team availability becomes the primary constraint

**Portfolio Approach Benefits:**
- Risk diversification across 150 entries
- Ability to play both popular and contrarian strategies simultaneously  
- Hedge against single-pick elimination
- Create multiple paths to final weeks

## Core Strategy Pillars

### 1. Massive Contrarian Value Exploitation
- Target teams with EV > 1.50 even at 25-35% elimination risk
- One successful contrarian pick can advance from 500,000 → 100,000 remaining
- Focus on "upset special" scenarios where 40%+ of pool gets eliminated

### 2. Future Value Optimization
- Reserve top 6-8 teams for weeks 12-18 exclusively
- Build 18-week roadmaps for each entry ensuring team availability
- Never waste elite teams on weeks with viable alternatives
- Account for playoff-bound team rest scenarios in weeks 17-18

### 3. Portfolio Diversification Matrix
- **Chalk Entries (20%):** Follow crowd on safest picks for steady advancement
- **Moderate Contrarian (50%):** Balanced EV plays with 15-25% elimination risk  
- **High Contrarian (25%):** Aggressive EV picks with 30-40% elimination risk
- **Future Value Preservation (5%):** Ultra-conservative, save all elite teams

### 4. Week-Specific Allocation Strategy
- **Weeks 1-4:** Heavy contrarian focus, establish advantage early
- **Weeks 5-8:** Balance contrarian with future value preservation
- **Weeks 9-12:** Moderate approach, position for late-season run
- **Weeks 13-18:** Deploy preserved elite teams strategically

## Portfolio Construction Algorithm

### Entry Distribution Framework
```python
def build_portfolio_allocation(week, remaining_entries, top_options):
    """
    Allocate 150 entries across available teams based on:
    - EV thresholds for each risk tier
    - Correlation limits (max 30% on any single team)
    - Future value preservation requirements
    - Remaining elite team constraints
    """
```

### Risk Tier Definitions
- **Tier 1 (Chalk):** W% > 75%, P% > 25%, EV > 0.95
- **Tier 2 (Moderate):** W% > 65%, P% < 20%, EV > 1.20  
- **Tier 3 (Contrarian):** W% > 55%, P% < 15%, EV > 1.40
- **Tier 4 (High Risk):** W% > 45%, P% < 10%, EV > 1.75

### Elite Team Preservation Rules
**Never Use Before Week 12:** Chiefs, Bills, Ravens, 49ers, Eagles, Lions
**Save for Weeks 15-18:** Teams with best Week 17-18 matchups
**Emergency Only:** Allow elite team usage if EV > 2.00

## Technology Implementation

### Data Pipeline
- **Primary:** SurvivorGrid API for EV/pick percentages
- **Secondary:** Multiple sportsbooks for line validation
- **Tertiary:** Social media sentiment for public pick trends
- **Real-time:** Injury reports and weather updates

### Portfolio Optimization Engine
```python
class MillionPlayerOptimizer:
    def optimize_weekly_allocation(self, available_teams, remaining_entries):
        """
        Use genetic algorithm to find optimal entry distribution:
        - Maximize portfolio EV while controlling correlation risk
        - Ensure future team availability constraints
        - Balance elimination risk across risk tiers
        """
    
    def simulate_season_outcomes(self, portfolio_strategy, simulations=50000):
        """
        Monte Carlo simulation accounting for:
        - Correlated eliminations from popular picks
        - Team availability constraints in late weeks
        - Probability of reaching final 1000 entries
        """
```

### Key Metrics Dashboard
- **Portfolio EV:** Weighted average across all 150 entries
- **Correlation Risk:** % of entries on single teams/correlated picks
- **Elite Team Reserves:** Remaining high-value options for late weeks
- **Advancement Probability:** Chance of 1+ entry reaching top 1000
- **Prize Probability:** Expected number of entries in prize positions

## Weekly Execution Process

### Tuesday Data Collection
1. Scrape updated SurvivorGrid data (W%, P%, EV)
2. Validate against multiple sportsbooks
3. Update future value projections based on team performance
4. Monitor public pick trends on social media

### Wednesday Analysis
1. Run portfolio optimization algorithm
2. Generate allocation recommendations across risk tiers
3. Identify highest EV contrarian opportunities
4. Validate team availability for remaining season

### Thursday Coordination
1. Distribute picks across 6 teammates
2. Ensure no duplicate entries on same team
3. Confirm future value preservation compliance
4. Set backup picks for injury/line movement scenarios

### Friday Final Review
1. Monitor for late-breaking news
2. Adjust allocations based on line movement
3. Confirm all 150 picks are optimally distributed
4. Submit entries before deadline

## Success Targets

### Primary Objectives
- **Advance 50+ entries to Week 12** (66% portfolio survival)
- **Advance 15+ entries to Week 16** (10% portfolio survival)  
- **Advance 3+ entries to Final Week** (2% portfolio survival)
- **Win Prize Money:** 20%+ probability of $25k+ payout

### Weekly KPIs
- Portfolio EV vs. public field average
- Risk tier performance vs. expectations
- Elite team preservation vs. competitors
- Correlation risk management effectiveness

## Competitive Advantages

### Scale Benefits
- 150 entries allow sophisticated diversification impossible for individual players
- Can simultaneously play multiple strategies (chalk + contrarian)
- Risk tolerance for high-EV contrarian picks
- Coordination prevents inefficient overlaps

### Analytical Edge
- Professional-grade portfolio optimization
- Multi-source data validation
- Historical pattern analysis for million-player dynamics
- Real-time adaptation to field composition changes

### Information Advantages
- Aggregate 6-person research capacity
- Multiple sportsbook monitoring
- Social media trend analysis for public sentiment
- Coordinated future value planning

## Risk Management

### Portfolio Constraints
- **Maximum Single Team:** 30% of entries (45 max)
- **Minimum Diversification:** 4+ teams per week
- **Elite Team Budget:** Reserve 6+ teams for weeks 13-18
- **Correlation Limits:** Avoid same-game/same-division concentrations

### Contingency Planning
- **Injury Protocols:** Backup picks ready by Thursday night
- **Line Movement:** Reallocation triggers if odds shift >10%
- **Weather Issues:** Alternative picks for outdoor games
- **Team Rest:** Account for playoff-clinched teams in Week 17-18

## Expected Outcomes

With optimal execution:
- **70%+ probability** of advancing entries to Week 15+
- **25%+ probability** of prize money ($1,000+ per person)
- **5%+ probability** of major prize ($5,000+ per person)
- **ROI Target:** 300%+ on entry fees through coordinated strategy

The million-player format rewards patience, precision, and the ability to capitalize on massive elimination events that individual players cannot effectively exploit.