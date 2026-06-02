import json
import time
import os
import hashlib
import subprocess
from datetime import datetime

def run_vtysh_cmd(container_name, cmd):
    try:
        # Run with a 3 second timeout to prevent hanging
        res = subprocess.run(
            ["docker", "exec", container_name, "vtysh", "-c", cmd],
            capture_output=True,
            text=True,
            timeout=3
        )
        if res.returncode == 0:
            return res.stdout
    except subprocess.TimeoutExpired:
        print(f"Timeout running command on {container_name}")
    except Exception as e:
        print(f"Error running command on {container_name}: {e}")
    return None

def clean_json_output(output):
    if not output:
        return ""
    start_idx = output.find('{')
    array_idx = output.find('[')
    
    if start_idx == -1 and array_idx == -1:
        return ""
    
    if start_idx == -1:
        idx = array_idx
    elif array_idx == -1:
        idx = start_idx
    else:
        idx = min(start_idx, array_idx)
        
    return output[idx:]

def get_ospf_data(container_name):
    # OSPF neighbors
    output = run_vtysh_cmd(container_name, "show ip ospf neighbor json")
    neighbors = {}
    if output:
        cleaned = clean_json_output(output)
        if cleaned:
            try:
                neighbors = json.loads(cleaned)
            except json.JSONDecodeError:
                pass
    
    # OSPF routes
    route_output = run_vtysh_cmd(container_name, "show ip route json")
    routes = {}
    if route_output:
        cleaned_route = clean_json_output(route_output)
        if cleaned_route:
            try:
                routes = json.loads(cleaned_route)
            except json.JSONDecodeError:
                pass
    
    return {"neighbors": neighbors, "routes": routes}

def get_router_id(container_name):
    out = run_vtysh_cmd(container_name, "show ip ospf json")
    if out:
        cleaned = clean_json_output(out)
        if cleaned:
            try:
                ospf_info = json.loads(cleaned)
                for instance, info in ospf_info.items():
                    if isinstance(info, dict) and "routerId" in info:
                        return info["routerId"]
            except json.JSONDecodeError:
                pass
    return None

def main():
    # containerlab prefixes names with 'clab-<lab_name>-<node_name>'
    routers = {
        'r1': 'clab-ospf-lab-r1',
        'r2': 'clab-ospf-lab-r2',
        'r3': 'clab-ospf-lab-r3',
        'r4': 'clab-ospf-lab-r4'
    }
    
    if not os.path.exists("incident_log.txt"):
        with open("incident_log.txt", "w") as f:
            f.write("OSPF Auditor Incident Log\n" + "="*30 + "\n")

    last_hash = None
    print("Starting OSPF polling...")

    while True:
        nodes = {}
        links = set()
        
        for name, container_name in routers.items():
            r_id = get_router_id(container_name)
            if r_id:
                nodes[r_id] = name
                
        # Fallback if OSPF not fully up or json structure differs: map by container name
        use_fallback = len(nodes) == 0
                
        network_state = {"nodes": [], "links": []}
        
        for r_id, r_name in nodes.items():
            network_state["nodes"].append({"id": r_id, "label": f"{r_name}\n({r_id})"})
            
        for name, container_name in routers.items():
            data = get_ospf_data(container_name)
            if not data: continue
            
            if use_fallback:
                # Add node fallback
                network_state["nodes"].append({"id": name, "label": name.upper()})
            
            current_node_id = name if use_fallback else next((r_id for r_id, r_name in nodes.items() if r_name == name), None)
            
            if not current_node_id: continue

            # Parse neighbors safely
            neighbors_dict = data.get("neighbors", {})
            if "neighbors" in neighbors_dict:
                neighbors_data = neighbors_dict["neighbors"]
            else:
                neighbors_data = neighbors_dict
                
            if isinstance(neighbors_data, dict):
                for nbr_id, nbr_list in neighbors_data.items():
                    if isinstance(nbr_list, dict):
                        nbr_list = [nbr_list]
                    if not isinstance(nbr_list, list):
                        continue
                    for nbr in nbr_list:
                        if not isinstance(nbr, dict):
                            continue
                        state = nbr.get("state", "")
                        if "Full" in state:
                            link_target = nbr.get("neighborId") or nbr.get("nbrId") or nbr_id
                            link = tuple(sorted([str(current_node_id), str(link_target)]))
                            links.add(link)
                            
                            if not use_fallback and link_target not in nodes:
                                nodes[link_target] = "unknown"
                                network_state["nodes"].append({"id": link_target, "label": f"Ext\n({link_target})"})
            elif isinstance(neighbors_data, list):
                for nbr in neighbors_data:
                    if not isinstance(nbr, dict):
                        continue
                    state = nbr.get("state", "")
                    if "Full" in state:
                        link_target = nbr.get("neighborId") or nbr.get("nbrId")
                        if link_target:
                            link = tuple(sorted([str(current_node_id), str(link_target)]))
                            links.add(link)
                            
                            if not use_fallback and link_target not in nodes:
                                nodes[link_target] = "unknown"
                                network_state["nodes"].append({"id": link_target, "label": f"Ext\n({link_target})"})
                            
        for link in links:
            network_state["links"].append({"source": link[0], "target": link[1]})
            
        # Deduplicate nodes in fallback mode
        if use_fallback:
            unique_nodes = {n['id']: n for n in network_state["nodes"]}
            network_state["nodes"] = list(unique_nodes.values())
            
        state_str = json.dumps(network_state, sort_keys=True)
        current_hash = hashlib.md5(state_str.encode()).hexdigest()
        
        if last_hash is not None and current_hash != last_hash:
            msg = f"\n[{datetime.now().isoformat()}] Topology state changed!"
            print(msg)
            with open("incident_log.txt", "a") as f:
                f.write(msg + "\n")
                
        if current_hash != last_hash:
            with open("network_state.json", "w") as f:
                json.dump(network_state, f, indent=2)
            last_hash = current_hash
            print(f"\n[{datetime.now().isoformat()}] State updated: {len(network_state['nodes'])} nodes, {len(network_state['links'])} links.")
            
        print(".", end="", flush=True)
        time.sleep(5)

if __name__ == "__main__":
    main()
