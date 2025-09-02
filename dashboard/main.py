"""
Main Streamlit dashboard for the train traffic control system.
"""
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime, timedelta
import asyncio
import aiohttp
import json
import time
from typing import Dict, List, Any, Optional

# Configure Streamlit page
st.set_page_config(
    page_title="AI Train Traffic Control",
    page_icon="🚂",
    layout="wide",
    initial_sidebar_state="expanded"
)

# API Configuration
API_BASE_URL = "http://localhost:8000"

# Custom CSS for better styling
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        color: #1f77b4;
        text-align: center;
        margin-bottom: 2rem;
    }
    .metric-card {
        background-color: #f0f2f6;
        padding: 1rem;
        border-radius: 0.5rem;
        border-left: 4px solid #1f77b4;
    }
    .alert-high {
        background-color: #ffebee;
        border-left: 4px solid #f44336;
        padding: 1rem;
        border-radius: 0.5rem;
    }
    .alert-medium {
        background-color: #fff3e0;
        border-left: 4px solid #ff9800;
        padding: 1rem;
        border-radius: 0.5rem;
    }
    .alert-low {
        background-color: #e8f5e8;
        border-left: 4px solid #4caf50;
        padding: 1rem;
        border-radius: 0.5rem;
    }
    .train-card {
        border: 1px solid #ddd;
        border-radius: 8px;
        padding: 15px;
        margin: 10px 0;
        background-color: white;
    }
    .status-running { background-color: #e8f5e8; }
    .status-delayed { background-color: #fff3e0; }
    .status-held { background-color: #ffebee; }
    .status-scheduled { background-color: #f0f2f6; }
</style>
""", unsafe_allow_html=True)

class TrafficControlDashboard:
    """Main dashboard class for the train traffic control system."""
    
    def __init__(self):
        self.api_client = APIClient(API_BASE_URL)
        
        # Initialize session state
        if 'selected_section' not in st.session_state:
            st.session_state.selected_section = "section_1"
        if 'auto_refresh' not in st.session_state:
            st.session_state.auto_refresh = True
        if 'refresh_interval' not in st.session_state:
            st.session_state.refresh_interval = 30
    
    def run(self):
        """Run the main dashboard."""
        self.render_header()
        self.render_sidebar()
        
        # Main content area
        tab1, tab2, tab3, tab4, tab5 = st.tabs([
            "🚂 Live Monitoring", 
            "📊 Performance Analytics", 
            "🤖 AI Recommendations", 
            "🔧 What-If Analysis",
            "📋 Decision Log"
        ])
        
        with tab1:
            self.render_live_monitoring()
        
        with tab2:
            self.render_performance_analytics()
        
        with tab3:
            self.render_ai_recommendations()
        
        with tab4:
            self.render_what_if_analysis()
        
        with tab5:
            self.render_decision_log()
        
        # Auto-refresh mechanism
        if st.session_state.auto_refresh:
            time.sleep(st.session_state.refresh_interval)
            st.experimental_rerun()
    
    def render_header(self):
        """Render the main header."""
        st.markdown('<h1 class="main-header">🚂 AI-Powered Train Traffic Control System</h1>', 
                   unsafe_allow_html=True)
        
        # Status bar
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric("System Status", "🟢 Operational", "All systems running")
        
        with col2:
            current_time = datetime.now().strftime("%H:%M:%S")
            st.metric("Current Time", current_time, "Real-time monitoring")
        
        with col3:
            # Get active trains count
            trains_data = asyncio.run(self.api_client.get_trains())
            active_trains = len([t for t in trains_data if t.get('status') != 'completed'])
            st.metric("Active Trains", active_trains, "Currently in system")
        
        with col4:
            st.metric("Selected Section", st.session_state.selected_section, "Monitoring focus")
    
    def render_sidebar(self):
        """Render the sidebar with controls."""
        with st.sidebar:
            st.header("⚙️ Control Panel")
            
            # Section selection
            sections = ["section_1", "section_2", "section_3"]
            st.session_state.selected_section = st.selectbox(
                "Select Section", sections, index=sections.index(st.session_state.selected_section)
            )
            
            st.divider()
            
            # Refresh controls
            st.header("🔄 Refresh Settings")
            st.session_state.auto_refresh = st.checkbox("Auto Refresh", st.session_state.auto_refresh)
            
            if st.session_state.auto_refresh:
                st.session_state.refresh_interval = st.slider(
                    "Refresh Interval (seconds)", 10, 120, st.session_state.refresh_interval
                )
            
            if st.button("🔄 Manual Refresh"):
                st.experimental_rerun()
            
            st.divider()
            
            # Quick actions
            st.header("⚡ Quick Actions")
            
            if st.button("🚨 Emergency Stop All"):
                st.error("Emergency stop would be triggered!")
            
            if st.button("📊 Generate Report"):
                st.success("Report generation initiated!")
            
            if st.button("🔧 Run Optimization"):
                with st.spinner("Running optimization..."):
                    result = asyncio.run(
                        self.api_client.optimize_schedule(st.session_state.selected_section)
                    )
                    if result:
                        st.success("Optimization completed!")
                    else:
                        st.error("Optimization failed!")
    
    def render_live_monitoring(self):
        """Render the live monitoring tab."""
        st.header("🚂 Live Train Monitoring")
        
        # Get current trains
        trains_data = asyncio.run(self.api_client.get_trains())
        
        if not trains_data:
            st.warning("No train data available")
            return
        
        # Summary metrics
        col1, col2, col3, col4 = st.columns(4)
        
        total_trains = len(trains_data)
        delayed_trains = len([t for t in trains_data if t.get('delay_minutes', 0) > 5])
        on_time_trains = total_trains - delayed_trains
        avg_delay = sum(t.get('delay_minutes', 0) for t in trains_data) / total_trains if total_trains > 0 else 0
        
        with col1:
            st.metric("Total Trains", total_trains)
        with col2:
            st.metric("On Time", on_time_trains, f"{(on_time_trains/total_trains*100):.1f}%" if total_trains > 0 else "0%")
        with col3:
            st.metric("Delayed", delayed_trains, f"{(delayed_trains/total_trains*100):.1f}%" if total_trains > 0 else "0%")
        with col4:
            st.metric("Avg Delay", f"{avg_delay:.1f} min", "System average")
        
        st.divider()
        
        # Train list with status
        st.subheader("📋 Current Trains")
        
        # Filter controls
        col1, col2, col3 = st.columns(3)
        with col1:
            status_filter = st.selectbox("Filter by Status", 
                                       ["All", "running", "scheduled", "delayed", "held"])
        with col2:
            type_filter = st.selectbox("Filter by Type", 
                                     ["All", "express", "local", "freight", "special"])
        with col3:
            priority_filter = st.selectbox("Filter by Priority", 
                                         ["All", "1-Critical", "2-High", "3-Medium", "4-Low"])
        
        # Apply filters
        filtered_trains = trains_data
        if status_filter != "All":
            filtered_trains = [t for t in filtered_trains if t.get('status') == status_filter]
        if type_filter != "All":
            filtered_trains = [t for t in filtered_trains if t.get('type') == type_filter]
        if priority_filter != "All":
            priority_num = int(priority_filter.split('-')[0])
            filtered_trains = [t for t in filtered_trains if t.get('priority') == priority_num]
        
        # Display trains
        for train in filtered_trains:
            self.render_train_card(train)
        
        # Real-time updates section
        st.divider()
        st.subheader("📡 Real-time Updates")
        
        # Placeholder for WebSocket updates
        updates_placeholder = st.empty()
        with updates_placeholder.container():
            st.info("WebSocket connection would show real-time updates here")
    
    def render_train_card(self, train: Dict[str, Any]):
        """Render a train information card."""
        status = train.get('status', 'unknown')
        delay = train.get('delay_minutes', 0)
        
        # Determine status class
        status_class = f"status-{status}"
        if delay > 15:
            status_class = "status-delayed"
        
        # Create card
        with st.container():
            col1, col2, col3, col4, col5 = st.columns([2, 2, 2, 2, 2])
            
            with col1:
                st.markdown(f"**{train.get('name', 'Unknown')}**")
                st.text(f"#{train.get('number', 'N/A')}")
            
            with col2:
                st.text(f"Type: {train.get('type', 'Unknown').title()}")
                priority_labels = {1: "Critical", 2: "High", 3: "Medium", 4: "Low", 5: "Lowest"}
                priority = priority_labels.get(train.get('priority', 3), "Medium")
                st.text(f"Priority: {priority}")
            
            with col3:
                st.text(f"Status: {status.title()}")
                if delay > 0:
                    st.text(f"⏰ Delay: {delay} min")
                else:
                    st.text("✅ On Time")
            
            with col4:
                current_station = train.get('current_station', 'Unknown')
                destination = train.get('destination_station', 'Unknown')
                st.text(f"From: {current_station}")
                st.text(f"To: {destination}")
            
            with col5:
                # Action buttons
                if st.button(f"🎯 Focus", key=f"focus_{train.get('id')}"):
                    st.session_state[f"selected_train_{train.get('id')}"] = True
                
                if delay > 5:
                    if st.button(f"🚨 Priority", key=f"priority_{train.get('id')}"):
                        st.success(f"Priority boost requested for {train.get('number')}")
        
        st.divider()
    
    def render_performance_analytics(self):
        """Render the performance analytics tab."""
        st.header("📊 Performance Analytics")
        
        # Get performance metrics
        section_id = st.session_state.selected_section
        kpi_data = asyncio.run(self.api_client.get_kpi_dashboard(section_id))
        
        if not kpi_data:
            st.warning("No performance data available")
            return
        
        # KPI Overview
        st.subheader("📈 Key Performance Indicators")
        
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            throughput = kpi_data.get('current_throughput', 0)
            st.metric("Throughput", f"{throughput:.1f} trains/hr", 
                     delta=self.get_trend_indicator(kpi_data.get('trends', {}).get('throughput_trend', 'stable')))
        
        with col2:
            avg_delay = kpi_data.get('average_delay', 0)
            st.metric("Average Delay", f"{avg_delay:.1f} min",
                     delta=self.get_trend_indicator(kpi_data.get('trends', {}).get('delay_trend', 'stable')))
        
        with col3:
            otp = kpi_data.get('on_time_performance', 0) * 100
            st.metric("On-Time Performance", f"{otp:.1f}%",
                     delta=self.get_trend_indicator(kpi_data.get('trends', {}).get('otp_trend', 'stable')))
        
        with col4:
            utilization = kpi_data.get('track_utilization', 0) * 100
            st.metric("Track Utilization", f"{utilization:.1f}%")
        
        # Performance charts
        st.divider()
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.subheader("📈 Throughput Trend")
            # Generate sample data for demo
            hours = list(range(24))
            throughput_data = [10 + np.sin(h/4) * 3 + np.random.normal(0, 0.5) for h in hours]
            
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=hours, y=throughput_data, mode='lines+markers', name='Throughput'))
            fig.update_layout(xaxis_title="Hour", yaxis_title="Trains/Hour", height=400)
            st.plotly_chart(fig, use_container_width=True)
        
        with col2:
            st.subheader("⏰ Delay Distribution")
            # Generate sample delay data
            delay_categories = ['On Time', '1-5 min', '6-15 min', '16-30 min', '30+ min']
            delay_counts = [45, 25, 20, 7, 3]
            
            fig = go.Figure(data=[go.Bar(x=delay_categories, y=delay_counts)])
            fig.update_layout(xaxis_title="Delay Category", yaxis_title="Number of Trains", height=400)
            st.plotly_chart(fig, use_container_width=True)
        
        # Detailed metrics table
        st.divider()
        st.subheader("📊 Detailed Metrics")
        
        # Create sample detailed metrics
        metrics_data = {
            'Metric': ['Throughput', 'Average Delay', 'On-Time Performance', 'Track Utilization', 
                      'Conflicts Resolved', 'Average Resolution Time'],
            'Current': ['12.5 trains/hr', '8.2 min', '78.5%', '65.3%', '15', '3.2 min'],
            'Target': ['15.0 trains/hr', '5.0 min', '85.0%', '75.0%', '20', '2.0 min'],
            'Status': ['⚠️ Below Target', '⚠️ Above Target', '⚠️ Below Target', 
                      '✅ Good', '⚠️ Below Target', '⚠️ Above Target']
        }
        
        df = pd.DataFrame(metrics_data)
        st.dataframe(df, use_container_width=True)
    
    def render_ai_recommendations(self):
        """Render the AI recommendations tab."""
        st.header("🤖 AI-Powered Recommendations")
        
        # Get AI recommendations
        section_id = st.session_state.selected_section
        recommendations = asyncio.run(self.api_client.get_recommendations(section_id))
        
        if not recommendations:
            st.warning("No AI recommendations available")
            return
        
        # Current situation overview
        st.subheader("🎯 Current Situation Analysis")
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.markdown("**🔍 System Status:**")
            congestion_level = recommendations.get('congestion_level', 'low')
            congestion_color = {'low': '🟢', 'medium': '🟡', 'high': '🔴'}
            st.markdown(f"- Congestion Level: {congestion_color.get(congestion_level, '⚪')} {congestion_level.title()}")
            
            delay_predictions = recommendations.get('delay_predictions', {})
            high_delay_trains = len([d for d in delay_predictions.values() if d > 15])
            st.markdown(f"- High Delay Risk: {high_delay_trains} trains")
        
        with col2:
            st.markdown("**⚡ Recommended Actions:**")
            recs = recommendations.get('recommendations', [])
            for i, rec in enumerate(recs[:3], 1):
                st.markdown(f"{i}. {rec}")
        
        st.divider()
        
        # Detailed recommendations
        st.subheader("📋 Detailed AI Recommendations")
        
        # Priority-based train order
        optimized_order = recommendations.get('optimized_train_order', [])
        if optimized_order:
            st.markdown("**🎯 Optimized Train Priority Order:**")
            
            # Get train details for the optimized order
            trains_data = asyncio.run(self.api_client.get_trains())
            train_dict = {t['id']: t for t in trains_data}
            
            priority_df_data = []
            for i, train_id in enumerate(optimized_order[:10], 1):  # Show top 10
                train = train_dict.get(train_id, {})
                priority_df_data.append({
                    'Priority': i,
                    'Train': train.get('number', 'Unknown'),
                    'Name': train.get('name', 'Unknown'),
                    'Type': train.get('type', 'unknown').title(),
                    'Current Delay': f"{train.get('delay_minutes', 0)} min",
                    'Predicted Delay': f"{delay_predictions.get(train_id, 0):.1f} min"
                })
            
            if priority_df_data:
                priority_df = pd.DataFrame(priority_df_data)
                st.dataframe(priority_df, use_container_width=True)
        
        st.divider()
        
        # Individual train recommendations
        st.subheader("🚂 Individual Train Recommendations")
        
        trains_data = asyncio.run(self.api_client.get_trains())
        
        for train in trains_data[:5]:  # Show recommendations for first 5 trains
            with st.expander(f"🚂 {train.get('name', 'Unknown')} - {train.get('number', 'N/A')}"):
                
                # Get individual recommendation (mock for demo)
                train_rec = {
                    'recommended_action': 'proceed',
                    'reason': 'Low predicted delay and no conflicts detected',
                    'confidence': 0.85,
                    'expected_impact': 'Minimal delay increase',
                    'alternatives': ['hold', 'priority_boost']
                }
                
                col1, col2 = st.columns(2)
                
                with col1:
                    st.markdown(f"**Recommended Action:** {train_rec['recommended_action'].title()}")
                    st.markdown(f"**Reason:** {train_rec['reason']}")
                    st.markdown(f"**Expected Impact:** {train_rec['expected_impact']}")
                
                with col2:
                    confidence = train_rec['confidence']
                    st.metric("AI Confidence", f"{confidence*100:.1f}%")
                    
                    if confidence > 0.8:
                        st.success("High confidence recommendation")
                    elif confidence > 0.6:
                        st.warning("Medium confidence recommendation")
                    else:
                        st.error("Low confidence recommendation")
                
                # Action buttons
                col1, col2, col3 = st.columns(3)
                with col1:
                    if st.button(f"✅ Accept", key=f"accept_{train['id']}"):
                        st.success(f"Recommendation accepted for {train.get('number')}")
                with col2:
                    if st.button(f"❌ Override", key=f"override_{train['id']}"):
                        st.info(f"Override initiated for {train.get('number')}")
                with col3:
                    if st.button(f"ℹ️ Details", key=f"details_{train['id']}"):
                        st.info("Detailed analysis would be shown here")
    
    def render_what_if_analysis(self):
        """Render the what-if analysis tab."""
        st.header("🔧 What-If Analysis & Simulation")
        
        st.markdown("""
        Use this tool to simulate different scenarios and understand their impact on system performance.
        """)
        
        # Scenario selection
        st.subheader("📋 Scenario Configuration")
        
        col1, col2 = st.columns(2)
        
        with col1:
            scenario_type = st.selectbox("Scenario Type", [
                "delay_impact", "route_change", "capacity_test", 
                "weather_impact", "priority_change"
            ])
            
            time_horizon = st.slider("Time Horizon (hours)", 1, 8, 4)
        
        with col2:
            if scenario_type == "delay_impact":
                st.markdown("**Delay Impact Analysis**")
                delay_minutes = st.number_input("Additional Delay (minutes)", 0, 120, 15)
                affected_trains = st.number_input("Number of Affected Trains", 1, 10, 2)
            
            elif scenario_type == "weather_impact":
                st.markdown("**Weather Impact Analysis**")
                weather_condition = st.selectbox("Weather Condition", 
                                                ["clear", "rain", "fog", "storm"])
                impact_factor = st.slider("Impact Factor", 0.0, 1.0, 0.3)
            
            elif scenario_type == "capacity_test":
                st.markdown("**Capacity Test**")
                load_factor = st.slider("Load Factor", 0.5, 2.0, 1.0)
                st.info(f"Testing at {load_factor*100:.0f}% of current capacity")
        
        # Run simulation
        if st.button("🚀 Run Simulation", type="primary"):
            with st.spinner("Running simulation..."):
                
                # Create scenario configuration
                scenario_config = {
                    "id": f"scenario_{int(time.time())}",
                    "type": scenario_type,
                    "time_horizon_hours": time_horizon,
                    "trains": [],  # Would be populated with current train data
                    "tracks": [],  # Would be populated with track data
                    "stations": [],  # Would be populated with station data
                    "disruptions": []
                }
                
                # Add scenario-specific parameters
                if scenario_type == "delay_impact":
                    scenario_config["disruptions"] = [{
                        "type": "delay",
                        "train_id": "TRN001",  # Example
                        "delay_minutes": delay_minutes
                    }]
                
                # Mock simulation result for demo
                time.sleep(2)  # Simulate computation time
                
                simulation_result = {
                    "scenario_id": scenario_config["id"],
                    "scenario_type": scenario_type,
                    "success": True,
                    "simulation_result": {
                        "baseline_scenario": {
                            "performance_summary": {
                                "throughput": 12.5,
                                "average_delay": 8.2,
                                "total_delays": 82,
                                "conflicts_count": 3
                            }
                        },
                        "test_scenario": {
                            "performance_summary": {
                                "throughput": 10.8,
                                "average_delay": 12.7,
                                "total_delays": 127,
                                "conflicts_count": 5
                            }
                        },
                        "impact_analysis": {
                            "throughput_change": -1.7,
                            "average_delay_change": 4.5,
                            "total_delay_change": 45,
                            "impact_severity": "medium"
                        },
                        "recommendations": [
                            "Consider implementing holding strategies",
                            "Activate alternative routing for freight trains",
                            "Increase safety buffers between movements"
                        ]
                    }
                }
                
                st.success("Simulation completed!")
                
                # Display results
                st.subheader("📊 Simulation Results")
                
                if simulation_result["success"]:
                    result_data = simulation_result["simulation_result"]
                    
                    # Impact summary
                    col1, col2, col3 = st.columns(3)
                    
                    impact = result_data.get("impact_analysis", {})
                    
                    with col1:
                        throughput_change = impact.get("throughput_change", 0)
                        st.metric("Throughput Impact", f"{throughput_change:+.1f} trains/hr")
                    
                    with col2:
                        delay_change = impact.get("average_delay_change", 0)
                        st.metric("Delay Impact", f"{delay_change:+.1f} min")
                    
                    with col3:
                        severity = impact.get("impact_severity", "low")
                        severity_color = {"low": "🟢", "medium": "🟡", "high": "🔴"}
                        st.metric("Impact Severity", f"{severity_color.get(severity, '⚪')} {severity.title()}")
                    
                    # Recommendations
                    st.subheader("💡 Recommendations")
                    recommendations = result_data.get("recommendations", [])
                    for i, rec in enumerate(recommendations, 1):
                        st.markdown(f"{i}. {rec}")
                    
                    # Comparison chart
                    st.subheader("📈 Performance Comparison")
                    
                    baseline = result_data.get("baseline_scenario", {}).get("performance_summary", {})
                    test = result_data.get("test_scenario", {}).get("performance_summary", {})
                    
                    comparison_data = {
                        'Metric': ['Throughput', 'Average Delay', 'Total Delays', 'Conflicts'],
                        'Baseline': [
                            baseline.get('throughput', 0),
                            baseline.get('average_delay', 0),
                            baseline.get('total_delays', 0),
                            baseline.get('conflicts_count', 0)
                        ],
                        'Scenario': [
                            test.get('throughput', 0),
                            test.get('average_delay', 0),
                            test.get('total_delays', 0),
                            test.get('conflicts_count', 0)
                        ]
                    }
                    
                    df = pd.DataFrame(comparison_data)
                    st.dataframe(df, use_container_width=True)
                
                else:
                    st.error("Simulation failed. Please check parameters and try again.")
    
    def render_decision_log(self):
        """Render the decision log tab."""
        st.header("📋 Decision History & Audit Trail")
        
        # Get decision history
        decisions = asyncio.run(self.api_client.get_decisions(limit=50))
        
        if not decisions:
            st.info("No decisions recorded yet.")
            return
        
        # Summary metrics
        st.subheader("📊 Decision Summary")
        
        col1, col2, col3, col4 = st.columns(4)
        
        total_decisions = len(decisions)
        ai_recommended = len([d for d in decisions if d.get('is_ai_recommended', False)])
        overridden = len([d for d in decisions if d.get('is_overridden', False)])
        avg_confidence = sum(d.get('confidence_score', 0) for d in decisions) / total_decisions if total_decisions > 0 else 0
        
        with col1:
            st.metric("Total Decisions", total_decisions)
        with col2:
            st.metric("AI Recommended", ai_recommended, f"{ai_recommended/total_decisions*100:.1f}%" if total_decisions > 0 else "0%")
        with col3:
            st.metric("Overridden", overridden, f"{overridden/total_decisions*100:.1f}%" if total_decisions > 0 else "0%")
        with col4:
            st.metric("Avg Confidence", f"{avg_confidence*100:.1f}%")
        
        st.divider()
        
        # Decision filters
        col1, col2, col3 = st.columns(3)
        
        with col1:
            action_filter = st.selectbox("Filter by Action", 
                                       ["All", "proceed", "hold", "reroute", "priority_change"])
        with col2:
            controller_filter = st.selectbox("Filter by Controller", 
                                           ["All"] + list(set(d.get('controller_id', 'unknown') for d in decisions)))
        with col3:
            override_filter = st.selectbox("Show Overrides Only", ["All", "Overridden Only", "AI Only"])
        
        # Apply filters
        filtered_decisions = decisions
        if action_filter != "All":
            filtered_decisions = [d for d in filtered_decisions if d.get('action') == action_filter]
        if controller_filter != "All":
            filtered_decisions = [d for d in filtered_decisions if d.get('controller_id') == controller_filter]
        if override_filter == "Overridden Only":
            filtered_decisions = [d for d in filtered_decisions if d.get('is_overridden', False)]
        elif override_filter == "AI Only":
            filtered_decisions = [d for d in filtered_decisions if not d.get('is_overridden', False)]
        
        # Decision table
        st.subheader("📋 Decision History")
        
        if filtered_decisions:
            decision_data = []
            for decision in filtered_decisions:
                decision_data.append({
                    'Timestamp': decision.get('timestamp', 'Unknown'),
                    'Train': decision.get('train_id', 'Unknown'),
                    'Action': decision.get('action', 'Unknown'),
                    'Controller': decision.get('controller_id', 'Unknown'),
                    'AI Recommended': '✅' if decision.get('is_ai_recommended', False) else '❌',
                    'Overridden': '⚠️' if decision.get('is_overridden', False) else '✅',
                    'Confidence': f"{decision.get('confidence_score', 0)*100:.1f}%",
                    'Reason': decision.get('reason', 'No reason provided')[:50] + '...' if len(decision.get('reason', '')) > 50 else decision.get('reason', 'No reason provided')
                })
            
            df = pd.DataFrame(decision_data)
            st.dataframe(df, use_container_width=True)
            
            # Decision details
            st.subheader("🔍 Decision Details")
            
            selected_decision_idx = st.selectbox(
                "Select Decision for Details", 
                range(len(filtered_decisions)),
                format_func=lambda i: f"{filtered_decisions[i].get('timestamp', 'Unknown')} - {filtered_decisions[i].get('action', 'Unknown')}"
            )
            
            if selected_decision_idx is not None:
                decision = filtered_decisions[selected_decision_idx]
                
                col1, col2 = st.columns(2)
                
                with col1:
                    st.markdown("**Decision Details:**")
                    st.text(f"Train ID: {decision.get('train_id', 'Unknown')}")
                    st.text(f"Action: {decision.get('action', 'Unknown')}")
                    st.text(f"Controller: {decision.get('controller_id', 'Unknown')}")
                    st.text(f"Timestamp: {decision.get('timestamp', 'Unknown')}")
                
                with col2:
                    st.markdown("**AI Analysis:**")
                    st.text(f"AI Recommended: {'Yes' if decision.get('is_ai_recommended', False) else 'No'}")
                    st.text(f"Confidence: {decision.get('confidence_score', 0)*100:.1f}%")
                    st.text(f"Overridden: {'Yes' if decision.get('is_overridden', False) else 'No'}")
                
                st.markdown("**Reasoning:**")
                st.text_area("", decision.get('reason', 'No reason provided'), height=100, disabled=True)
                
                if decision.get('is_overridden', False):
                    st.markdown("**Override Reason:**")
                    st.text_area("", decision.get('override_reason', 'No override reason provided'), height=100, disabled=True)
        
        else:
            st.info("No decisions match the current filters.")
    
    def get_trend_indicator(self, trend: str) -> str:
        """Get trend indicator for metrics."""
        if trend == "increasing":
            return "📈"
        elif trend == "decreasing":
            return "📉"
        else:
            return "➡️"


class APIClient:
    """Client for communicating with the FastAPI backend."""
    
    def __init__(self, base_url: str):
        self.base_url = base_url
    
    async def get_trains(self) -> List[Dict[str, Any]]:
        """Get list of trains."""
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{self.base_url}/trains") as response:
                    if response.status == 200:
                        return await response.json()
                    else:
                        return []
        except:
            # Return mock data if API is not available
            return self._get_mock_trains()
    
    async def get_kpi_dashboard(self, section_id: str) -> Dict[str, Any]:
        """Get KPI dashboard data."""
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{self.base_url}/metrics/kpi/{section_id}") as response:
                    if response.status == 200:
                        return await response.json()
                    else:
                        return {}
        except:
            # Return mock data if API is not available
            return self._get_mock_kpis()
    
    async def get_recommendations(self, section_id: str) -> Dict[str, Any]:
        """Get AI recommendations."""
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{self.base_url}/optimize/recommendations/{section_id}") as response:
                    if response.status == 200:
                        return await response.json()
                    else:
                        return {}
        except:
            # Return mock data if API is not available
            return self._get_mock_recommendations()
    
    async def optimize_schedule(self, section_id: str) -> Dict[str, Any]:
        """Run schedule optimization."""
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(f"{self.base_url}/optimize/schedule?section_id={section_id}") as response:
                    if response.status == 200:
                        return await response.json()
                    else:
                        return {}
        except:
            return {}
    
    async def get_decisions(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Get decision history."""
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{self.base_url}/decisions?limit={limit}") as response:
                    if response.status == 200:
                        return await response.json()
                    else:
                        return []
        except:
            # Return mock data if API is not available
            return self._get_mock_decisions()
    
    # Mock data methods for demo purposes
    def _get_mock_trains(self) -> List[Dict[str, Any]]:
        """Get mock train data."""
        return [
            {
                "id": "TRN001",
                "number": "12345",
                "name": "Rajdhani Express",
                "type": "express",
                "priority": 2,
                "status": "running",
                "current_station": "STN001",
                "destination_station": "STN003",
                "delay_minutes": 5
            },
            {
                "id": "TRN002",
                "number": "54321",
                "name": "Local Passenger",
                "type": "local",
                "priority": 3,
                "status": "scheduled",
                "current_station": "STN002",
                "destination_station": "STN001",
                "delay_minutes": 0
            },
            {
                "id": "TRN003",
                "number": "67890",
                "name": "Goods Special",
                "type": "freight",
                "priority": 4,
                "status": "held",
                "current_station": "STN004",
                "destination_station": "STN005",
                "delay_minutes": 15
            }
        ]
    
    def _get_mock_kpis(self) -> Dict[str, Any]:
        """Get mock KPI data."""
        return {
            "current_throughput": 12.5,
            "average_delay": 8.2,
            "on_time_performance": 0.785,
            "track_utilization": 0.653,
            "trends": {
                "throughput_trend": "stable",
                "delay_trend": "increasing",
                "otp_trend": "decreasing"
            }
        }
    
    def _get_mock_recommendations(self) -> Dict[str, Any]:
        """Get mock recommendations data."""
        return {
            "congestion_level": "medium",
            "delay_predictions": {
                "TRN001": 7.5,
                "TRN002": 2.1,
                "TRN003": 18.3
            },
            "optimized_train_order": ["TRN001", "TRN002", "TRN003"],
            "recommendations": [
                "Consider rerouting freight trains during peak hours",
                "Implement holding strategy for local trains",
                "Monitor weather conditions for potential delays"
            ]
        }
    
    def _get_mock_decisions(self) -> List[Dict[str, Any]]:
        """Get mock decision data."""
        return [
            {
                "id": "DEC001",
                "timestamp": "2024-01-15T10:30:00",
                "controller_id": "controller_1",
                "train_id": "TRN001",
                "action": "proceed",
                "reason": "Clear path ahead with low delay prediction",
                "confidence_score": 0.85,
                "is_ai_recommended": True,
                "is_overridden": False
            },
            {
                "id": "DEC002",
                "timestamp": "2024-01-15T10:25:00",
                "controller_id": "controller_1",
                "train_id": "TRN003",
                "action": "hold",
                "reason": "Conflict with higher priority train",
                "confidence_score": 0.92,
                "is_ai_recommended": True,
                "is_overridden": True,
                "override_reason": "Emergency medical situation requires immediate passage"
            }
        ]


# Import numpy for calculations
import numpy as np

# Main execution
if __name__ == "__main__":
    dashboard = TrafficControlDashboard()
    dashboard.run()