# Final Optimized Portfolio Generator
# Properly enforces no-team-reuse rule and maximizes realistic survival

import pandas as pd
import numpy as np
from typing import Dict, List, Tuple, Optional
import random
from dataclasses import dataclass
from collections import defaultdict
import yaml
import os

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
    theoretical_survival: float
    risk_tier: str

class FinalOptimizedSimulator:
    def load_config(self):
        """Load configuration from YAML file"""
        
        # Get the directory of this script
        script_dir = os.path.dirname(os.path.abspath(__file__))
        config_path = os.path.join(script_dir, "../../config/settings.yaml")
        
        try:
            with open(config_path, 'r') as file:
                config = yaml.safe_load(file)
                return config
        except Exception as e:
            print(f"Warning: Could not load config from {config_path}: {e}")
            # Return default config with absolute paths
            base_dir = os.path.join(script_dir, "../..")
            return {
                'data_sources': {
                    'input_file': os.path.join(base_dir, 'ai-training/survivorgrid_week1_data.csv')
                }
            }
    
    def __init__(self):
        # Load config
        self.config = self.load_config()
        
        # Load data - handle both config structures
        if 'data' in self.config and 'input_file' in self.config['data']:
            data_file = self.config['data']['input_file']
        elif 'data_sources' in self.config and 'input_file' in self.config['data_sources']:
            data_file = self.config['data_sources']['input_file']
        else:
            # Fallback to default
            script_dir = os.path.dirname(os.path.abspath(__file__))
            data_file = os.path.join(script_dir, '../../ai-training/survivorgrid_week1_data.csv')
        
        # Handle relative paths
        if not os.path.isabs(data_file):
            script_dir = os.path.dirname(os.path.abspath(__file__))
            data_file = os.path.join(script_dir, data_file)
            
        self.df = pd.read_csv(data_file)
        self.team_names = {
            'PHI': 'Eagles', 'DEN': 'Broncos', 'WSH': 'Commanders', 'ARI': 'Cardinals',
            'CIN': 'Bengals', 'JAX': 'Jaguars', 'LAR': 'Rams', 'KC': 'Chiefs',
            'PIT': 'Steelers', 'NE': 'Patriots', 'GB': 'Packers', 'BAL': 'Ravens',
            'SF': '49ers', 'MIN': 'Vikings', 'TB': 'Buccaneers', 'IND': 'Colts',
            'MIA': 'Dolphins', 'ATL': 'Falcons', 'CHI': 'Bears', 'SEA': 'Seahawks',
            'BUF': 'Bills', 'DET': 'Lions', 'LV': 'Raiders', 'NYJ': 'Jets',
            'LAC': 'Chargers', 'HOU': 'Texans', 'CAR': 'Panthers', 'CLE': 'Browns',
            'NO': 'Saints', 'NYG': 'Giants', 'TEN': 'Titans', 'DAL': 'Cowboys'
        }
        
        # Elite teams for late season
        self.elite_teams = {'KC', 'BUF', 'BAL', 'SF', 'PHI', 'DET'}
        self.simulation_count = 10000

    def parse_week_data(self) -> Dict[int, Dict[str, TeamOption]]:
        """Parse weekly data with realistic win probabilities"""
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
                
                for week in range(1, 19):
                    week_col = f'Week {week}'
                    if week_col in row and pd.notna(row[week_col]):
                        matchup = str(row[week_col]).strip()
                        if matchup and matchup != 'BYE':
                            spread = self.extract_spread(matchup)
                            spread_win_pct = self.spread_to_win_probability(spread)
                            
                            # Use the better of spread-based or season average
                            adjusted_win_pct = max(spread_win_pct, win_pct * 0.85)
                            
                            # Small boost for elite teams in late weeks
                            if team in self.elite_teams and week >= 13:
                                adjusted_win_pct = min(83.0, adjusted_win_pct * 1.02)
                            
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
        prob = 100 / (1 + np.exp(-spread / 3.3))
        return max(15.0, min(85.0, prob))

    def generate_optimized_sequence(self, week_data: Dict[int, Dict[str, TeamOption]], 
                                  strategy_type: str, random_seed: int) -> List[str]:
        """Generate legal sequence with no team reuse"""
        random.seed(random_seed)  # For reproducible diversity
        used_teams = set()
        picks = []
        
        for week in range(1, 19):
            available_teams = {k: v for k, v in week_data.get(week, {}).items() 
                             if k not in used_teams}
            
            if not available_teams:
                # If no teams available, we've hit a dead end
                picks.append('ELIMINATED')
                break
            
            pick = self.select_optimal_pick(available_teams, week, strategy_type, used_teams)
            picks.append(pick)
            used_teams.add(pick)
        
        # Pad with ELIMINATED if sequence ended early
        while len(picks) < 18:
            picks.append('ELIMINATED')
        
        return picks

    def select_optimal_pick(self, available_teams: Dict[str, TeamOption], 
                          week: int, strategy_type: str, used_teams: set) -> str:
        """Select optimal team for the week"""
        
        # Elite team preservation
        if week < 13:
            non_elite = {k: v for k, v in available_teams.items() 
                        if k not in self.elite_teams}
            if non_elite:
                available_teams = non_elite
        
        # Strategy-based selection
        if strategy_type == 'ultra_conservative':
            # Always highest win percentage
            return max(available_teams.items(), key=lambda x: x[1].win_pct)[0]
        elif strategy_type == 'survival_focused':
            # High win percentage with slight EV consideration
            scored_teams = {k: v.win_pct * 0.9 + v.ev * 10 
                          for k, v in available_teams.items()}
            return max(scored_teams.items(), key=lambda x: x[1])[0]
        elif strategy_type == 'balanced':
            # Balance win percentage and EV
            scored_teams = {k: v.win_pct * 0.7 + v.ev * 30
                          for k, v in available_teams.items()}
            return max(scored_teams.items(), key=lambda x: x[1])[0]
        else:  # contrarian
            # Highest EV among reasonable win percentages
            reasonable_teams = {k: v for k, v in available_teams.items() 
                              if v.win_pct >= 60.0}
            if reasonable_teams:
                return max(reasonable_teams.items(), key=lambda x: x[1].ev)[0]
            else:
                return max(available_teams.items(), key=lambda x: x[1].win_pct)[0]

    def calculate_theoretical_survival(self, picks: List[str], 
                                     week_data: Dict[int, Dict[str, TeamOption]]) -> float:
        """Calculate theoretical survival probability"""
        cumulative_prob = 1.0
        
        for week, pick in enumerate(picks, 1):
            if pick in ['BYE', 'ELIMINATED']:
                if pick == 'ELIMINATED':
                    return 0.0  # Dead end
                continue
                
            team_data = week_data.get(week, {}).get(pick)
            if not team_data:
                return 0.0
            
            win_prob = team_data.win_pct / 100
            cumulative_prob *= win_prob
            
        return cumulative_prob

    def monte_carlo_evaluation(self, picks: List[str], 
                              week_data: Dict[int, Dict[str, TeamOption]]) -> Tuple[float, float]:
        """Monte Carlo simulation"""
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
            if pick in ['BYE', 'ELIMINATED']:
                if pick == 'ELIMINATED':
                    return week - 1, False
                continue
                
            team_data = week_data.get(week, {}).get(pick)
            if not team_data:
                return week - 1, False
            
            win_prob = team_data.win_pct / 100
            if random.random() > win_prob:
                return week, False
        
        return 18, True

    def generate_final_portfolio(self) -> pd.DataFrame:
        """Generate final optimized portfolio"""
        print("🏈 Starting Final Optimized 18-Week Season Simulation...")
        print(f"📊 Running {self.simulation_count:,} Monte Carlo simulations per entry...")
        print("🎯 Enforcing strict no-team-reuse rule")
        
        week_data = self.parse_week_data()
        print(f"📅 Parsed data for {len(week_data)} weeks")
        
        # Strategy distribution for maximum diversity
        strategies = ['ultra_conservative', 'survival_focused', 'balanced', 'contrarian']
        strategy_counts = [60, 50, 25, 15]  # Distribution for 150 entries
        
        all_entries = []
        
        for entry_id in range(1, 151):
            group_id = ((entry_id - 1) // 25) + 1
            
            if entry_id % 25 == 1:
                print(f"\n🎯 Generating Final Optimized Group {group_id} (Entries {(group_id-1)*25+1}-{group_id*25})...")
            
            # Select strategy
            if entry_id <= strategy_counts[0]:
                strategy = strategies[0]
            elif entry_id <= sum(strategy_counts[:2]):
                strategy = strategies[1]
            elif entry_id <= sum(strategy_counts[:3]):
                strategy = strategies[2]
            else:
                strategy = strategies[3]
            
            # Generate sequence with unique seed for diversity
            picks = self.generate_optimized_sequence(week_data, strategy, entry_id)
            
            # Evaluate
            avg_survival, win_prob = self.monte_carlo_evaluation(picks, week_data)
            theoretical_survival = self.calculate_theoretical_survival(picks, week_data)
            
            # Convert to team names
            pick_names = []
            for pick in picks:
                if pick == 'ELIMINATED':
                    pick_names.append('ELIMINATED')
                else:
                    pick_names.append(self.team_names.get(pick, pick))
            sequence_str = ' → '.join(pick_names)
            
            # Risk tier
            if theoretical_survival > 0.02:
                risk_tier = 'safe'
            elif theoretical_survival > 0.01:
                risk_tier = 'moderate'
            elif theoretical_survival > 0.005:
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
                theoretical_survival=theoretical_survival,
                risk_tier=risk_tier
            )
            
            all_entries.append(entry)
            
            # Show group summary
            if entry_id % 25 == 0:
                group_entries = all_entries[-25:]
                avg_win_prob = np.mean([e.win_probability for e in group_entries])
                avg_survival = np.mean([e.expected_survival_weeks for e in group_entries])
                avg_theoretical = np.mean([e.theoretical_survival for e in group_entries])
                valid_sequences = len([e for e in group_entries if 'ELIMINATED' not in e.full_season_sequence_names])
                print(f"   Average Win Probability: {avg_win_prob:.1%}")
                print(f"   Average Survival Weeks: {avg_survival:.1f}")
                print(f"   Average Theoretical Survival: {avg_theoretical:.2%}")
                print(f"   Valid 18-week sequences: {valid_sequences}/25")
        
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
                'Theoretical_Survival': round(entry.theoretical_survival, 4),
                'Risk_Tier': entry.risk_tier
            }
            for entry in all_entries
        ])
        
        return portfolio_df

def main():
    """Main execution function"""
    try:
        simulator = FinalOptimizedSimulator()
        portfolio_df = simulator.generate_final_portfolio()
        
        # Save results
        script_dir = os.path.dirname(os.path.abspath(__file__))
        output_file = os.path.join(script_dir, '../../portfolio_final_optimized_150entries.csv')
        portfolio_df.to_csv(output_file, index=False)
        
        # Analysis
        print(f"\n🎉 Final Optimized Portfolio Generated!")
        print(f"📁 Saved to: {output_file}")
        
        # Filter out eliminated sequences for analysis
        valid_df = portfolio_df[~portfolio_df['Full_Season_Team_Names'].str.contains('ELIMINATED')]
        eliminated_count = len(portfolio_df) - len(valid_df)
        
        print(f"\n📈 Portfolio Summary:")
        print(f"   Total Entries: {len(portfolio_df)}")
        print(f"   Valid 18-week sequences: {len(valid_df)}")
        print(f"   Eliminated sequences (dead ends): {eliminated_count}")
        
        if len(valid_df) > 0:
            print(f"   Average Win Probability (valid): {valid_df['Win_Probability'].mean():.2%}")
            print(f"   Average Theoretical Survival (valid): {valid_df['Theoretical_Survival'].mean():.2%}")
            print(f"   Expected Season Winners: {valid_df['Win_Probability'].sum():.1f}")
            print(f"   Average Survival Weeks (valid): {valid_df['Expected_Survival_Weeks'].mean():.1f}")
            
            # Best sequences
            best_sequences = valid_df.nlargest(5, 'Theoretical_Survival')
            print(f"\n🏆 Top 5 Valid Sequences:")
            for _, entry in best_sequences.iterrows():
                print(f"   Entry {entry['Entry_ID']}: {entry['Theoretical_Survival']:.3%} theoretical, {entry['Expected_Survival_Weeks']:.1f} avg weeks")
        
        return portfolio_df
        
    except Exception as e:
        print(f"❌ Error generating portfolio: {str(e)}")
        import traceback
        traceback.print_exc()
        return None

if __name__ == "__main__":
    portfolio = main()
