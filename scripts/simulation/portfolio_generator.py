#The purpose of this file is to use the weekly game metrics to create predictions for a diversified portfolio of 150 entries into the ESPN Eliminator Fantasy Football pool.
import pandas as pd
import numpy as np
from typing import Dict, List, Tuple, Optional
import random
from dataclasses import dataclass
from collections import defaultdict
import itertools
import yaml
import os
from pathlib import Path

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
        print("Using default settings...")
        return get_default_config()
    except yaml.YAMLError as e:
        print(f"❌ Error parsing YAML configuration: {e}")
        return get_default_config()

def get_default_config() -> Dict:
    """Return default configuration if YAML file is not available"""
    return {
        'simulation': {'monte_carlo_runs': 10000},
        'elite_teams': {'teams': ['KC', 'BUF', 'BAL', 'SF', 'PHI', 'DET']},
        'constraints': {
            'min_win_probability': 15.0,
            'max_win_probability': 85.0,
            'spread_conversion_factor': 3.3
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

class SeasonSimulator:
    def __init__(self, data_file: str = None, config_path: str = "../../config/settings.yaml"):
        # Load configuration
        self.config = load_config(config_path)
        
        # Set data file from config if not provided
        if data_file is None:
            data_file = self.config.get('data', {}).get('input_file', 'survivorgrid_week1_data.csv')
        
        self.df = pd.read_csv(data_file)
        self.team_names = self.config.get('team_names', {})
        
        # Elite teams to preserve for late season
        self.elite_teams = set(self.config.get('elite_teams', {}).get('teams', ['KC', 'BUF', 'BAL', 'SF', 'PHI', 'DET']))
        self.simulation_count = self.config.get('simulation', {}).get('monte_carlo_runs', 10000)
        
        # Constraints from config
        constraints = self.config.get('constraints', {})
        self.min_win_prob = constraints.get('min_win_probability', 15.0)
        self.max_win_prob = constraints.get('max_win_probability', 85.0)
        self.spread_factor = constraints.get('spread_conversion_factor', 3.3)
        
    def parse_week_data(self) -> Dict[int, Dict[str, TeamOption]]:
        """Parse all 18 weeks of data from the CSV"""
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
                
                # Parse weekly matchups
                for week in range(1, 19):
                    week_col = f'Week {week}'
                    if week_col in row and pd.notna(row[week_col]):
                        matchup = str(row[week_col]).strip()
                        if matchup and matchup != 'BYE':
                            # Estimate weekly win probability based on spread
                            spread = self.extract_spread(matchup)
                            weekly_win_pct = self.spread_to_win_probability(spread)
                            
                            # Use the better of spread-based or overall win percentage
                            # This helps ensure we don't underestimate good teams
                            adjusted_win_pct = max(weekly_win_pct, win_pct * 0.8)
                            
                            week_data[week][team] = TeamOption(
                                team=team,
                                ev=ev * (adjusted_win_pct / win_pct) if win_pct > 0 else ev,
                                win_pct=adjusted_win_pct,
                                pick_pct=pick_pct / 18,  # Distribute across weeks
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
        """Convert point spread to win probability using standard formula"""
        if spread == 0:
            return 50.0
        # Standard formula: P(win) = 1 / (1 + e^(-spread/spread_factor))
        prob = 100 / (1 + np.exp(-spread / self.spread_factor))
        return max(self.min_win_prob, min(self.max_win_prob, prob))
    
    def generate_season_strategy(self, week_data: Dict[int, Dict[str, TeamOption]], 
                               strategy_type: str) -> List[str]:
        """Generate an 18-week pick sequence based on strategy type"""
        used_teams = set()
        picks = []
        
        for week in range(1, 19):
            available_teams = {k: v for k, v in week_data.get(week, {}).items() 
                             if k not in used_teams}
            
            if not available_teams:
                # Emergency: reuse best available team
                available_teams = week_data.get(week, {})
            
            if not available_teams:
                picks.append('BYE')
                continue
            
            pick = self.select_weekly_pick(available_teams, week, strategy_type, used_teams)
            picks.append(pick)
            used_teams.add(pick)
        
        return picks
    
    def select_weekly_pick(self, available_teams: Dict[str, TeamOption], 
                          week: int, strategy_type: str, used_teams: set) -> str:
        """Select optimal pick for the week based on strategy"""
        
        # Get elite team preservation settings from config
        elite_config = self.config.get('elite_teams', {})
        preserve_until_week = elite_config.get('preserve_until_week', 12)
        emergency_ev_threshold = elite_config.get('emergency_usage_ev_threshold', 2.00)
        
        if strategy_type == 'conservative':
            # Prioritize highest win% early, save elite teams for late
            if week <= preserve_until_week:
                # Avoid elite teams early unless emergency EV
                non_elite = {k: v for k, v in available_teams.items() 
                           if k not in self.elite_teams or v.ev >= emergency_ev_threshold}
                if non_elite:
                    return max(non_elite.items(), key=lambda x: x[1].win_pct)[0]
            return max(available_teams.items(), key=lambda x: x[1].win_pct)[0]
        
        elif strategy_type == 'contrarian':
            # Maximize EV, willing to take risks
            return max(available_teams.items(), key=lambda x: x[1].ev)[0]
        
        elif strategy_type == 'balanced':
            # Balance win% and EV with configurable weights
            week_strategy = self._get_week_strategy_config(week)
            win_weight = 0.6
            ev_weight = 40
            
            # Adjust weights based on week strategy
            if week_strategy.get('focus') == 'contrarian':
                ev_weight = 60
                win_weight = 0.4
            
            scored_teams = {k: v.win_pct * win_weight + v.ev * ev_weight 
                          for k, v in available_teams.items()}
            return max(scored_teams.items(), key=lambda x: x[1])[0]
        
        elif strategy_type == 'elite_preservation':
            # Aggressively save elite teams until configured week
            if week <= preserve_until_week:
                non_elite = {k: v for k, v in available_teams.items() 
                           if k not in self.elite_teams}
                if non_elite:
                    return max(non_elite.items(), key=lambda x: x[1].win_pct)[0]
            return max(available_teams.items(), key=lambda x: x[1].win_pct)[0]
        
        else:  # experimental/random
            weights = [team.ev * team.win_pct for team in available_teams.values()]
            teams = list(available_teams.keys())
            if weights and sum(weights) > 0:
                return np.random.choice(teams, p=np.array(weights)/sum(weights))
            return random.choice(teams) if teams else 'BYE'
    
    def _get_week_strategy_config(self, week: int) -> Dict:
        """Get week-specific strategy configuration"""
        week_strategies = self.config.get('week_strategy', {})
        
        for period_name, period_config in week_strategies.items():
            week_range = period_config.get('range', [])
            if len(week_range) == 2 and week_range[0] <= week <= week_range[1]:
                return period_config
        
        # Default configuration
        return {'focus': 'balanced'}
    
    def simulate_season_outcome(self, picks: List[str], 
                               week_data: Dict[int, Dict[str, TeamOption]]) -> Tuple[int, bool]:
        """Simulate a single season outcome for a pick sequence"""
        for week, pick in enumerate(picks, 1):
            if pick == 'BYE':
                continue
                
            team_data = week_data.get(week, {}).get(pick)
            if not team_data:
                return week - 1, False  # Eliminated due to unavailable pick
            
            # Simulate game outcome
            win_prob = team_data.win_pct / 100
            if random.random() > win_prob:
                return week, False  # Eliminated this week
        
        return 18, True  # Survived full season
    
    def monte_carlo_evaluation(self, picks: List[str], 
                              week_data: Dict[int, Dict[str, TeamOption]]) -> Tuple[float, float]:
        """Run Monte Carlo simulation for a pick sequence"""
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
    
    def calculate_survival_probability(self, picks: List[str], 
                                     week_data: Dict[int, Dict[str, TeamOption]]) -> float:
        """Calculate theoretical survival probability for a pick sequence"""
        cumulative_prob = 1.0
        
        for week, pick in enumerate(picks, 1):
            if pick == 'BYE':
                continue
                
            team_data = week_data.get(week, {}).get(pick)
            if not team_data:
                return 0.0  # Invalid pick sequence
            
            win_prob = team_data.win_pct / 100
            cumulative_prob *= win_prob
            
        return cumulative_prob
    
    def generate_survival_optimized_strategy(self, week_data: Dict[int, Dict[str, TeamOption]], 
                                           strategy_type: str) -> List[str]:
        """Generate strategy optimized for maximum survival probability"""
        survival_config = self.config.get('survival_optimization', {})
        enhanced_strategies = self.config.get('enhanced_strategies', {})
        
        # Get strategy-specific parameters
        strategy_config = enhanced_strategies.get(strategy_type, {})
        min_win_threshold = strategy_config.get('min_win_threshold', 65.0)
        
        used_teams = set()
        picks = []
        
        # Get team usage rules
        ultra_elite = set(survival_config.get('never_use_before_week_13', []))
        playoff_teams = set(survival_config.get('save_for_playoffs', []))
        early_workhorses = set(survival_config.get('early_season_workhorses', []))
        
        for week in range(1, 19):
            available_teams = {k: v for k, v in week_data.get(week, {}).items() 
                             if k not in used_teams}
            
            if not available_teams:
                # Emergency: allow team reuse if necessary
                available_teams = week_data.get(week, {})
            
            if not available_teams:
                picks.append('BYE')
                continue
            
            # Apply survival-focused filtering
            filtered_teams = self._filter_teams_for_survival(
                available_teams, week, strategy_type, ultra_elite, playoff_teams, early_workhorses, min_win_threshold
            )
            
            if not filtered_teams:
                filtered_teams = available_teams  # Fallback
            
            # Select best team for survival
            pick = self._select_survival_optimized_pick(filtered_teams, week, strategy_type)
            picks.append(pick)
            used_teams.add(pick)
        
        return picks
    
    def _filter_teams_for_survival(self, available_teams: Dict[str, TeamOption], 
                                 week: int, strategy_type: str, ultra_elite: set, 
                                 playoff_teams: set, early_workhorses: set, 
                                 min_win_threshold: float) -> Dict[str, TeamOption]:
        """Filter teams based on survival optimization rules"""
        filtered = {}
        
        for team, option in available_teams.items():
            # Skip teams below win threshold
            if option.win_pct < min_win_threshold:
                continue
            
            # Ultra-elite preservation
            if team in ultra_elite and week < 13:
                continue
            
            # Playoff team preservation  
            if team in playoff_teams and week < 10:
                # Only use if exceptional value
                if option.ev < 2.0:
                    continue
            
            # Prefer early workhorses in early weeks
            if week <= 6 and team in early_workhorses:
                # Boost their effective value
                option.effective_value = option.win_pct * 1.2
            else:
                option.effective_value = option.win_pct
            
            filtered[team] = option
        
        return filtered
    
    def _select_survival_optimized_pick(self, teams: Dict[str, TeamOption], 
                                      week: int, strategy_type: str) -> str:
        """Select team optimized for survival probability"""
        survival_config = self.config.get('survival_optimization', {})
        
        # Get week-specific minimum win probability
        if week <= 6:
            min_win_pct = survival_config.get('early_season_min_win_pct', 70.0)
        elif week <= 12:
            min_win_pct = survival_config.get('mid_season_min_win_pct', 65.0)  
        else:
            min_win_pct = survival_config.get('late_season_min_win_pct', 75.0)
        
        # Filter by minimum win percentage
        qualified_teams = {k: v for k, v in teams.items() 
                          if v.win_pct >= min_win_pct}
        
        if not qualified_teams:
            qualified_teams = teams  # Fallback
        
        if strategy_type == 'ultra_conservative':
            # Always pick highest win percentage
            return max(qualified_teams.items(), key=lambda x: x[1].win_pct)[0]
        
        elif strategy_type == 'survival_focused':
            # Balance win% with future value
            scored_teams = {}
            for team, option in qualified_teams.items():
                # Heavy weight on win probability, light weight on future value
                score = option.win_pct * 0.85 + option.future_value * 15
                scored_teams[team] = score
            return max(scored_teams.items(), key=lambda x: x[1])[0]
        
        elif strategy_type == 'smart_contrarian':
            # Contrarian but with survival bias
            scored_teams = {}
            for team, option in qualified_teams.items():
                # Balance EV with win probability
                score = option.ev * 30 + option.win_pct * 0.7
                scored_teams[team] = score
            return max(scored_teams.items(), key=lambda x: x[1])[0]
        
        else:
            # Default: highest win percentage
            return max(qualified_teams.items(), key=lambda x: x[1].win_pct)[0]
    
    def generate_portfolio_group(self, week_data: Dict[int, Dict[str, TeamOption]], 
                                group_id: int) -> List[PortfolioEntry]:
        """Generate 25 diversified entries for a portfolio group with survival focus"""
        # Get strategy configuration - now include survival-focused strategies
        strategy_config = self.config.get('strategy', {})
        base_strategies = strategy_config.get('strategies', ['conservative', 'contrarian', 'balanced', 'elite_preservation', 'experimental'])
        
        # Add survival-focused strategies
        survival_strategies = ['ultra_conservative', 'survival_focused', 'smart_contrarian']
        all_strategies = base_strategies + survival_strategies
        
        # Rebalance strategy distribution for better survival
        survival_dist = {
            'ultra_conservative': 8,    # 32% - Maximum survival focus
            'survival_focused': 6,      # 24% - Balanced survival approach  
            'conservative': 4,          # 16% - Traditional conservative
            'smart_contrarian': 3,      # 12% - Safer contrarian plays
            'elite_preservation': 2,    # 8% - Future value focus
            'balanced': 1,              # 4% - Traditional balanced
            'experimental': 1           # 4% - Experimental
        }
        
        entries = []
        strategy_counts = {strategy: 0 for strategy in all_strategies}
        
        # Generate entries based on survival-focused distribution
        for i in range(25):
            entry_id = (group_id - 1) * 25 + i + 1
            
            # Select strategy based on survival distribution
            selected_strategy = self._select_survival_strategy_for_entry(i, survival_dist, all_strategies)
            strategy_counts[selected_strategy] += 1
            
            # Generate pick sequence with survival optimization
            if selected_strategy in survival_strategies:
                picks = self.generate_survival_optimized_strategy(week_data, selected_strategy)
            else:
                picks = self.generate_season_strategy(week_data, selected_strategy)
            
            # Calculate both Monte Carlo and theoretical survival
            avg_survival, win_prob = self.monte_carlo_evaluation(picks, week_data)
            theoretical_survival = self.calculate_survival_probability(picks, week_data)
            
            # Convert to team names
            pick_names = [self.team_names.get(pick, pick) for pick in picks]
            sequence_str = ' → '.join(pick_names)
            
            # Determine risk tier based on survival probability
            risk_tier = self._determine_survival_risk_tier(selected_strategy, win_prob, theoretical_survival)
            
            entries.append(PortfolioEntry(
                entry_id=entry_id,
                portfolio_group=group_id,
                week_1_pick=picks[0],
                full_season_sequence=picks,
                full_season_sequence_names=sequence_str,
                expected_survival_weeks=avg_survival,
                win_probability=win_prob,
                risk_tier=risk_tier
            ))
        
        print(f"   Survival-focused strategy distribution: {strategy_counts}")
        return entries
    
    def _select_strategy_for_entry(self, entry_index: int, strategy_dist: Dict, strategies: List[str]) -> str:
        """Select strategy for entry based on distribution configuration"""
        # If we have distribution targets, use them
        if strategy_dist:
            # Calculate cumulative targets
            total_assigned = 0
            for strategy in strategies:
                target = strategy_dist.get(strategy, 0)
                if entry_index < total_assigned + target:
                    return strategy
                total_assigned += target
            
            # Fallback to experimental if we exceed targets
            return 'experimental'
        else:
            # Fallback to original cycling method
            return strategies[entry_index % len(strategies)]
    
    def _determine_risk_tier(self, strategy_type: str, win_prob: float) -> str:
        """Determine risk tier based on strategy and win probability using config"""
        risk_tiers = self.config.get('risk_tiers', {})
        
        # Strategy-based tier assignment with config validation
        if strategy_type == 'conservative':
            chalk_config = risk_tiers.get('chalk', {})
            min_win_pct = chalk_config.get('min_win_percentage', 75.0) / 100
            if win_prob > min_win_pct * 0.8:  # 80% of threshold
                return 'chalk'
        
        if strategy_type == 'contrarian':
            return 'contrarian'
        
        # Win probability based classification
        high_risk_config = risk_tiers.get('high_risk', {})
        if win_prob < high_risk_config.get('min_win_percentage', 45.0) / 100 * 0.001:  # Very low threshold
            return 'high_risk'
        
        return 'moderate'
    
    def optimize_full_season_portfolio(self) -> pd.DataFrame:
        """Generate complete 150-entry portfolio with 18-week sequences"""
        print("🏈 Starting 18-Week Season Simulation...")
        print(f"📊 Running {self.simulation_count:,} Monte Carlo simulations per entry...")
        
        # Parse all weekly data
        week_data = self.parse_week_data()
        print(f"📅 Parsed data for {len(week_data)} weeks")
        
        # Generate 6 portfolio groups of 25 entries each
        all_entries = []
        
        for group_id in range(1, 7):
            print(f"\n🎯 Generating Portfolio Group {group_id} (Entries {(group_id-1)*25+1}-{group_id*25})...")
            group_entries = self.generate_portfolio_group(week_data, group_id)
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
    
    def generate_summary_stats(self, portfolio_df: pd.DataFrame) -> Dict:
        """Generate comprehensive portfolio statistics"""
        summary = {
            'total_entries': len(portfolio_df),
            'total_groups': portfolio_df['Portfolio_Group'].nunique(),
            'average_win_probability': portfolio_df['Win_Probability'].mean(),
            'median_win_probability': portfolio_df['Win_Probability'].median(),
            'average_survival_weeks': portfolio_df['Expected_Survival_Weeks'].mean(),
            'expected_season_winners': portfolio_df['Win_Probability'].sum(),
            'risk_tier_distribution': portfolio_df['Risk_Tier'].value_counts().to_dict(),
            'week1_team_distribution': portfolio_df['Week_1_Pick'].value_counts().head(10).to_dict(),
            'group_performance': portfolio_df.groupby('Portfolio_Group').agg({
                'Win_Probability': ['mean', 'std'],
                'Expected_Survival_Weeks': ['mean', 'std']
            }).round(4).to_dict()
        }
        return summary

    def _select_survival_strategy_for_entry(self, entry_index: int, survival_dist: Dict, strategies: List[str]) -> str:
        """Select strategy for entry based on survival-focused distribution"""
        # Calculate cumulative targets
        total_assigned = 0
        for strategy in strategies:
            target = survival_dist.get(strategy, 0)
            if entry_index < total_assigned + target:
                return strategy
            total_assigned += target
        
        # Fallback to ultra_conservative if we exceed targets
        return 'ultra_conservative'
    
    def _determine_survival_risk_tier(self, strategy_type: str, win_prob: float, theoretical_survival: float) -> str:
        """Determine risk tier based on survival probability"""
        if theoretical_survival > 0.10:  # 10%+ theoretical season survival
            return 'ultra_safe'
        elif theoretical_survival > 0.05:  # 5%+ theoretical season survival
            return 'safe'
        elif theoretical_survival > 0.02:  # 2%+ theoretical season survival  
            return 'moderate'
        elif theoretical_survival > 0.01:  # 1%+ theoretical season survival
            return 'risky'
        else:
            return 'high_risk'

def main():
    """Main execution function"""
    try:
        print("🚀 Initializing 18-Week NFL Eliminator Portfolio Generator...")
        
        # Initialize simulator with config
        simulator = SeasonSimulator()
        
        # Generate optimized portfolio
        portfolio_df = simulator.optimize_full_season_portfolio()
        
        # Generate summary statistics
        summary = simulator.generate_summary_stats(portfolio_df)
        
        # Save portfolio to CSV (use config path)
        # postpend timestamp to filename to avoid overwriting       
        output_file_base = simulator.config.get('data', {}).get('output_file', '../../portfolio_season_150entries.csv')
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M")
        output_file = f"{os.path.splitext(output_file_base)[0]}_{timestamp}{os.path.splitext(output_file_base)[1]}"
        portfolio_df.to_csv(output_file, index=False)
        
        print(f"\n🎉 Portfolio Generated Successfully!")
        print(f"📁 Saved to: {output_file}")
        print(f"\n📈 Portfolio Summary:")
        print(f"   Total Entries: {summary['total_entries']}")
        print(f"   Portfolio Groups: {summary['total_groups']}")
        print(f"   Average Win Probability: {summary['average_win_probability']:.2%}")
        print(f"   Expected Season Winners: {summary['expected_season_winners']:.1f}")
        print(f"   Average Survival Weeks: {summary['average_survival_weeks']:.1f}")
        
        print(f"\n🎯 Risk Tier Distribution:")
        for tier, count in summary['risk_tier_distribution'].items():
            percentage = (count / summary['total_entries']) * 100
            print(f"   {tier.capitalize()}: {count} entries ({percentage:.1f}%)")
        
        print(f"\n🏈 Top Week 1 Picks:")
        for team, count in summary['week1_team_distribution'].items():
            percentage = (count / summary['total_entries']) * 100
            team_name = simulator.team_names.get(team, team)
            print(f"   {team_name} ({team}): {count} entries ({percentage:.1f}%)")
        
        print(f"\n📊 Portfolio Group Performance:")
        for group in range(1, 7):
            group_data = portfolio_df[portfolio_df['Portfolio_Group'] == group]
            avg_win = group_data['Win_Probability'].mean()
            avg_survival = group_data['Expected_Survival_Weeks'].mean()
            print(f"   Group {group}: {avg_win:.2%} win rate, {avg_survival:.1f} avg weeks")
        
        return portfolio_df
        
    except Exception as e:
        print(f"❌ Error generating portfolio: {str(e)}")
        import traceback
import datetime
        traceback.print_exc()
        return None

if __name__ == "__main__":
    portfolio = main()

def _select_survival_strategy_for_entry(self, entry_index: int, survival_dist: Dict, strategies: List[str]) -> str:
        """Select strategy for entry based on survival-focused distribution"""
        # Calculate cumulative targets
        total_assigned = 0
        for strategy in strategies:
            target = survival_dist.get(strategy, 0)
            if entry_index < total_assigned + target:
                return strategy
            total_assigned += target
        
        # Fallback to ultra_conservative if we exceed targets
        return 'ultra_conservative'
    
    def _determine_survival_risk_tier(self, strategy_type: str, win_prob: float, theoretical_survival: float) -> str:
        """Determine risk tier based on survival probability"""
        if theoretical_survival > 0.10:  # 10%+ theoretical season survival
            return 'ultra_safe'
        elif theoretical_survival > 0.05:  # 5%+ theoretical season survival
            return 'safe'
        elif theoretical_survival > 0.02:  # 2%+ theoretical season survival  
            return 'moderate'
        elif theoretical_survival > 0.01:  # 1%+ theoretical season survival
            return 'risky'
        else:
            return 'high_risk'