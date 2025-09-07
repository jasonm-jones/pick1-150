# Enhanced Survival-Focused Portfolio Generator
# This version optimizes for deeper season survival

import pandas as pd
import numpy as np
from typing import Dict, List, Tuple, Optional
import random
from dataclasses import dataclass
from collections import defaultdict
import yaml

@dataclass
class TeamOption:
    team: str
    ev: float
    win_pct: float
    pick_pct: float
    future_value: float
    week: int

@dataclass
class PortfolioEntry:
    entry_id: int
    portfolio_group: int
    week_1_pick: str
    full_season_sequence: List[str]
    full_season_sequence_names: str
    expected_survival_weeks: float
    win_probability: float
    risk_tier: str

def load_config(config_path: str = "../../config/settings.yaml") -> Dict:
    """Load configuration from YAML file"""
    try:
        with open(config_path, 'r') as file:
            config = yaml.safe_load(file)
        return config
    except FileNotFoundError:
        print(f"❌ Configuration file not found: {config_path}")
        return get_default_config()
    except yaml.YAMLError as e:
        print(f"❌ Error parsing YAML configuration: {e}")
        return get_default_config()

def get_default_config() -> Dict:
    """Return default configuration with survival optimization"""
    return {
        'simulation': {'monte_carlo_runs': 10000},
        'elite_teams': {'teams': ['KC', 'BUF', 'BAL', 'SF', 'PHI', 'DET']},
        'constraints': {
            'min_win_probability': 15.0,
            'max_win_probability': 85.0,
            'spread_conversion_factor': 3.3
        },
        'survival_optimization': {
            'min_weekly_win_pct': 72.0,  # Higher threshold for survival
            'ultra_conservative_threshold': 78.0,
            'preserve_elite_until_week': 13
        },
        'team_names': {
            'PHI': 'Eagles', 'DEN': 'Broncos', 'WSH': 'Commanders', 'ARI': 'Cardinals',
            'CIN': 'Bengals', 'JAX': 'Jaguars', 'LAR': 'Rams', 'KC': 'Chiefs',
            'PIT': 'Steelers', 'NE': 'Patriots', 'GB': 'Packers', 'BAL': 'Ravens',
            'SF': '49ers', 'MIN': 'Vikings', 'TB': 'Buccaneers', 'IND': 'Colts',
            'MIA': 'Dolphins', 'ATL': 'Falcons', 'CHI': 'Bears', 'SEA': 'Seahawks',
            'BUF': 'Bills', 'DET': 'Lions', 'LV': 'Raiders', 'NYJ': 'Jets',
            'LAC': 'Chargers', 'HOU': 'Texans', 'CAR': 'Panthers', 'CLE': 'Browns',
            'NO': 'Saints', 'NYG': 'Giants', 'TEN': 'Titans', 'DAL': 'Cowboys'
        }
    }

class SurvivalOptimizedSimulator:
    def __init__(self, config_path: str = "../../config/settings.yaml"):
        self.config = load_config(config_path)
        
        # Load data
        data_file = self.config.get('data', {}).get('input_file', '../../ai-training/survivorgrid_week1_data.csv')
        self.df = pd.read_csv(data_file)
        self.team_names = self.config.get('team_names', {})
        
        # Survival optimization settings
        survival_config = self.config.get('survival_optimization', {})
        self.min_weekly_win_pct = survival_config.get('min_weekly_win_pct', 72.0)
        self.ultra_conservative_threshold = survival_config.get('ultra_conservative_threshold', 78.0)
        self.preserve_elite_until = survival_config.get('preserve_elite_until_week', 13)
        
        # Elite teams
        self.elite_teams = set(self.config.get('elite_teams', {}).get('teams', ['KC', 'BUF', 'BAL', 'SF', 'PHI', 'DET']))
        self.simulation_count = self.config.get('simulation', {}).get('monte_carlo_runs', 10000)
        
        # Win probability settings
        constraints = self.config.get('constraints', {})
        self.min_win_prob = constraints.get('min_win_probability', 15.0)
        self.max_win_prob = constraints.get('max_win_probability', 85.0)
        self.spread_factor = constraints.get('spread_conversion_factor', 3.3)

    def parse_week_data(self) -> Dict[int, Dict[str, TeamOption]]:
        """Parse weekly data with survival optimization bias"""
        week_data = defaultdict(dict)
        
        for _, row in self.df.iterrows():
            try:
                team = str(row['Team']).replace('"', '').strip()
                ev = float(str(row['EV']).replace('"', ''))
                win_pct = float(str(row['W%']).replace('"', ''))
                pick_pct = float(str(row['P%']).replace('"', ''))
                future_value = float(str(row['Future Value']).replace('"', ''))
                
                # Skip eliminated teams
                if str(row.get('Result', '')).strip() == 'L':
                    continue
                
                # Parse weekly matchups with survival bias
                for week in range(1, 19):
                    week_col = f'Week {week}'
                    if week_col in row and pd.notna(row[week_col]):
                        matchup = str(row[week_col]).strip()
                        if matchup and matchup != 'BYE':
                            spread = self.extract_spread(matchup)
                            weekly_win_pct = self.spread_to_win_probability(spread)
                            
                            # Boost win percentage for survival optimization
                            # Use the higher of spread-based or season average (with 80% floor)
                            adjusted_win_pct = max(weekly_win_pct, win_pct * 0.9)
                            
                            # Extra boost for elite teams in late weeks
                            if team in self.elite_teams and week >= 13:
                                adjusted_win_pct = min(85.0, adjusted_win_pct * 1.05)
                            
                            week_data[week][team] = TeamOption(
                                team=team,
                                ev=ev,
                                win_pct=adjusted_win_pct,
                                pick_pct=pick_pct / 18,
                                future_value=future_value,
                                week=week
                            )
            except (ValueError, TypeError):
                continue
                
        return week_data

    def extract_spread(self, matchup: str) -> float:
        """Extract point spread from matchup string"""
        try:
            if '+' in matchup:
                return -float(matchup.split('+')[1])
            elif '-' in matchup:
                return float(matchup.split('-')[1])
            else:
                return 0.0
        except Exception:
            return 0.0

    def spread_to_win_probability(self, spread: float) -> float:
        """Convert point spread to win probability"""
        if spread == 0:
            return 50.0
        prob = 100 / (1 + np.exp(-spread / self.spread_factor))
        return max(self.min_win_prob, min(self.max_win_prob, prob))

    def generate_survival_optimized_sequence(self, week_data: Dict[int, Dict[str, TeamOption]], 
                                           strategy_type: str) -> List[str]:
        """Generate pick sequence optimized for maximum survival"""
        used_teams = set()
        picks = []
        
        for week in range(1, 19):
            available_teams = {k: v for k, v in week_data.get(week, {}).items() 
                             if k not in used_teams}
            
            if not available_teams:
                # Emergency: allow reuse if absolutely necessary
                available_teams = week_data.get(week, {})
            
            if not available_teams:
                picks.append('BYE')
                continue
            
            # Apply survival-focused filtering
            pick = self.select_survival_pick(available_teams, week, strategy_type)
            picks.append(pick)
            used_teams.add(pick)
        
        return picks

    def select_survival_pick(self, available_teams: Dict[str, TeamOption], 
                           week: int, strategy_type: str) -> str:
        """Select team with survival optimization"""
        
        # Filter teams by minimum win percentage based on week and strategy
        if strategy_type == 'ultra_conservative':
            min_threshold = self.ultra_conservative_threshold
        elif week <= 6:
            min_threshold = self.min_weekly_win_pct
        elif week <= 12:
            min_threshold = self.min_weekly_win_pct - 2.0
        else:
            min_threshold = self.ultra_conservative_threshold
        
        # Filter teams meeting threshold
        qualified_teams = {k: v for k, v in available_teams.items() 
                          if v.win_pct >= min_threshold}
        
        if not qualified_teams:
            # Lower threshold if no teams qualify
            qualified_teams = {k: v for k, v in available_teams.items() 
                             if v.win_pct >= min_threshold - 5.0}
        
        if not qualified_teams:
            qualified_teams = available_teams  # Ultimate fallback
        
        # Elite team preservation logic
        if week < self.preserve_elite_until:
            non_elite = {k: v for k, v in qualified_teams.items() 
                        if k not in self.elite_teams}
            if non_elite:
                qualified_teams = non_elite
        
        # Select highest win percentage team
        return max(qualified_teams.items(), key=lambda x: x[1].win_pct)[0]

    def monte_carlo_evaluation(self, picks: List[str], 
                              week_data: Dict[int, Dict[str, TeamOption]]) -> Tuple[float, float]:
        """Run Monte Carlo simulation for survival analysis"""
        total_weeks = 0
        wins = 0
        
        for _ in range(self.simulation_count):
            weeks_survived, won = self.simulate_season_outcome(picks, week_data)
            total_weeks += weeks_survived
            if won:
                wins += 1
        
        avg_survival = total_weeks / self.simulation_count
        win_probability = wins / self.simulation_count
        
        return avg_survival, win_probability

    def simulate_season_outcome(self, picks: List[str], 
                               week_data: Dict[int, Dict[str, TeamOption]]) -> Tuple[int, bool]:
        """Simulate single season outcome"""
        for week, pick in enumerate(picks, 1):
            if pick == 'BYE':
                continue
                
            team_data = week_data.get(week, {}).get(pick)
            if not team_data:
                return week - 1, False
            
            win_prob = team_data.win_pct / 100
            if random.random() > win_prob:
                return week, False
        
        return 18, True

    def generate_survival_portfolio(self) -> pd.DataFrame:
        """Generate survival-optimized 150-entry portfolio"""
        print("🏈 Starting Survival-Optimized 18-Week Season Simulation...")
        print(f"📊 Running {self.simulation_count:,} Monte Carlo simulations per entry...")
        print(f"🎯 Minimum weekly win threshold: {self.min_weekly_win_pct}%")
        
        week_data = self.parse_week_data()
        print(f"📅 Parsed data for {len(week_data)} weeks")
        
        # Survival-focused strategy distribution
        strategies = [
            'ultra_conservative',  # 40% - Maximum survival focus
            'survival_focused',    # 35% - High survival with some EV
            'conservative',        # 20% - Traditional conservative
            'smart_balanced'       # 5% - Balanced with survival bias
        ]
        
        strategy_counts = [60, 45, 30, 15]  # Distribution for 150 entries
        
        all_entries = []
        entry_id = 1
        
        for group_id in range(1, 7):
            print(f"\n🎯 Generating Survival-Focused Group {group_id} (Entries {(group_id-1)*25+1}-{group_id*25})...")
            
            group_entries = []
            for i in range(25):
                # Select strategy based on distribution
                strategy_index = (entry_id - 1) % len(strategies)
                if entry_id <= strategy_counts[0]:
                    strategy = strategies[0]
                elif entry_id <= sum(strategy_counts[:2]):
                    strategy = strategies[1]
                elif entry_id <= sum(strategy_counts[:3]):
                    strategy = strategies[2]
                else:
                    strategy = strategies[3]
                
                # Generate survival-optimized sequence
                picks = self.generate_survival_optimized_sequence(week_data, strategy)
                
                # Evaluate survival
                avg_survival, win_prob = self.monte_carlo_evaluation(picks, week_data)
                
                # Convert to team names
                pick_names = [self.team_names.get(pick, pick) for pick in picks]
                sequence_str = ' → '.join(pick_names)
                
                # Determine risk tier based on survival
                if win_prob > 0.15:
                    risk_tier = 'ultra_safe'
                elif win_prob > 0.08:
                    risk_tier = 'safe'
                elif win_prob > 0.04:
                    risk_tier = 'moderate'
                elif win_prob > 0.02:
                    risk_tier = 'risky'
                else:
                    risk_tier = 'high_risk'
                
                entry = PortfolioEntry(
                    entry_id=entry_id,
                    portfolio_group=group_id,
                    week_1_pick=picks[0],
                    full_season_sequence=picks,
                    full_season_sequence_names=sequence_str,
                    expected_survival_weeks=avg_survival,
                    win_probability=win_prob,
                    risk_tier=risk_tier
                )
                
                group_entries.append(entry)
                entry_id += 1
            
            all_entries.extend(group_entries)
            
            # Show group summary
            avg_win_prob = np.mean([e.win_probability for e in group_entries])
            avg_survival = np.mean([e.expected_survival_weeks for e in group_entries])
            print(f"   Average Win Probability: {avg_win_prob:.1%}")
            print(f"   Average Survival Weeks: {avg_survival:.1f}")
        
        # Convert to DataFrame
        portfolio_df = pd.DataFrame([
            {
                'Entry_ID': entry.entry_id,
                'Portfolio_Group': entry.portfolio_group,
                'Week_1_Pick': entry.week_1_pick,
                'Week_1_Team_Name': self.team_names.get(entry.week_1_pick, entry.week_1_pick),
                'Full_Season_Sequence': ' → '.join(entry.full_season_sequence),
                'Full_Season_Team_Names': entry.full_season_sequence_names,
                'Expected_Survival_Weeks': round(entry.expected_survival_weeks, 2),
                'Win_Probability': round(entry.win_probability, 4),
                'Risk_Tier': entry.risk_tier
            }
            for entry in all_entries
        ])
        
        return portfolio_df

def main():
    """Main execution function with survival optimization"""
    try:
        simulator = SurvivalOptimizedSimulator()
        portfolio_df = simulator.generate_survival_portfolio()
        
        # Save results
        output_file = '../../portfolio_survival_optimized_150entries.csv'
        portfolio_df.to_csv(output_file, index=False)
        
        # Generate summary
        print(f"\n🎉 Survival-Optimized Portfolio Generated!")
        print(f"📁 Saved to: {output_file}")
        print(f"\n📈 Portfolio Summary:")
        print(f"   Total Entries: {len(portfolio_df)}")
        print(f"   Average Win Probability: {portfolio_df['Win_Probability'].mean():.2%}")
        print(f"   Expected Season Winners: {portfolio_df['Win_Probability'].sum():.1f}")
        print(f"   Average Survival Weeks: {portfolio_df['Expected_Survival_Weeks'].mean():.1f}")
        print(f"   Entries Surviving 10+ Weeks: {len(portfolio_df[portfolio_df['Expected_Survival_Weeks'] >= 10])}")
        print(f"   Entries Surviving 15+ Weeks: {len(portfolio_df[portfolio_df['Expected_Survival_Weeks'] >= 15])}")
        
        print(f"\n🎯 Risk Tier Distribution:")
        risk_dist = portfolio_df['Risk_Tier'].value_counts()
        for tier, count in risk_dist.items():
            percentage = (count / len(portfolio_df)) * 100
            print(f"   {tier.capitalize()}: {count} entries ({percentage:.1f}%)")
        
        print(f"\n🏈 Top Week 1 Picks:")
        week1_dist = portfolio_df['Week_1_Pick'].value_counts().head(10)
        for team, count in week1_dist.items():
            percentage = (count / len(portfolio_df)) * 100
            team_name = simulator.team_names.get(team, team)
            print(f"   {team_name} ({team}): {count} entries ({percentage:.1f}%)")
        
        return portfolio_df
        
    except Exception as e:
        print(f"❌ Error generating portfolio: {str(e)}")
        import traceback
        traceback.print_exc()
        return None

if __name__ == "__main__":
    portfolio = main()
