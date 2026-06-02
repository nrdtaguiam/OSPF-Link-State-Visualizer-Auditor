# OSPF Autonomous Auditor & Visualizer

This project is a Python-based autonomous auditing agent and live visualizer for an OSPF network running on **Containerlab** with **FRRouting (FRR)**.

## Project Structure

* **`topology.yml`**: A Containerlab definition for a 4-router diamond topology.
* **`auditor_agent.py`**: The main Python orchestration script that polls the OSPF state via the Docker daemon.
* **`requirements.txt`**: Python dependencies needed to run the agent (`docker`).
* **`index.html`**: A live visual frontend using **Vis.js** that actively reads the exported network state.
* **`network_state.json`**: (Auto-generated) Represents the latest topology state parsed by the Python agent.
* **`incident_log.txt`**: (Auto-generated) A running log of all topology state changes detected over time.

## Architecture & How it Works

1. **Network Simulation:** Containerlab deploys 4 Linux containers running the `frrouting/frr:latest` image.
2. **Data Collection:** The Python agent uses the Docker SDK to run `vtysh -c 'show ip ospf neighbor json'` and `vtysh -c 'show ip route json'` inside the containers.
3. **State Hashing:** It parses the JSON output, maps the active links and nodes, and hashes the state. If a change occurs, an incident is written to the log and the JSON state is updated.
4. **Live Visualization:** The `index.html` frontend polls `network_state.json` every few seconds to dynamically draw and update the network topology graph.

## Setup Instructions

### 1. Deploy the Network Lab
You must run this in an environment that supports Containerlab (e.g., WSL2 Ubuntu, Native Linux).
```bash
sudo clab deploy -t topology.yml
```

### 2. Install Dependencies
Install the required Python packages for the auditing agent:
```bash
pip install -r requirements.txt
```

### 3. Run the Auditing Agent
Start the polling loop. Keep this process running in your terminal:
```bash
python auditor_agent.py
```

### 4. Open the Visualizer
To view the live network map, you can serve the directory using Python's built-in HTTP server:
```bash
python -m http.server 8000
```
Then, open your web browser and navigate to: `http://localhost:8000`

## Teardown

To destroy the lab environment and remove the containers, run:
```bash
sudo clab destroy -t topology.yml
```
