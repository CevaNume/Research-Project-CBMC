import os
import sys
import subprocess
import re
import csv
import matplotlib.pyplot as plt
import statistics
import signal

def export_to_latex_table(plot_data, output_path, basename):
    latex_lines = []
    
    # 1. Write the precise target LaTeX table layout
    latex_lines.append(r"\begin{table}[!h]")
    latex_lines.append(r"\centering")
    latex_lines.append(r"\begin{tabular}{@{}llrrrr@{}}")
    latex_lines.append(r"\toprule")
    latex_lines.append(r"$k$ & Outcome & Time (s) & RAM (MB) & Variables & Clauses \\")
    latex_lines.append(r"\midrule")
    
    # 2. Iterate and format data exactly to match pattern specifications
    for i in range(len(plot_data["k"])):
        k = plot_data["k"][i]
        outcome = plot_data["outcome"][i]
        t = plot_data["time"][i]
        m = plot_data["memory"][i]
        v = plot_data["variables"][i]
        c = plot_data["clauses"][i]
        
        # String formatting matches target whitespace alignment patterns
        # Integers format using standard thousands separator commas
        latex_lines.append(f"{k:<4} & {outcome:<7} & {t:<9.2f} & {m:<9.2f} & {v:<10,} & {c:<10,} \\\\")
        
    # 3. Add closing structures
    latex_lines.append(f"\\caption{{Impact of Unwinding Bound ($k$) on Model Checking Complexity for {basename}}}")
    latex_lines.append(f"\\label{{tab:{basename.lower()}}}")
    latex_lines.append(r"\bottomrule")
    latex_lines.append(r"\end{tabular}")
    latex_lines.append(r"\end{table}")
    
    # 4. Save to a file
    with open(output_path, "w") as f:
        f.write("\n".join(latex_lines))

# 1. Validation and Setup
if len(sys.argv) < 3:
    print("Usage: python sweep.py <--optimization-option> <filename.c>")
    sys.exit(1)

c_file = sys.argv[2]
opt = sys.argv[1]
function = sys.argv[3] if len(sys.argv) >= 4 else None
basename = os.path.splitext(os.path.basename(c_file))[0]
output_dir = f"results_{basename}_{opt[2:]}"
os.makedirs(output_dir, exist_ok=True)

# Configurations
unwind_values = [5, 10, 20, 50, 100]
# unwind_values = [1, 5, 10, 20, 25, 30]
runs_per_k = 1

# Storage extended to track background SAT Metrics cleanly
plot_data = {"k": [], "outcome": [], "time": [], "memory": [], "variables": [], "clauses": []}

print(f"Starting parameter sweep for {c_file} with option {opt}...")

timeout = False

# 2. Execution and Parsing Loop
for k in unwind_values:
    times = []
    mems = []
    variables_runs = []
    clauses_runs = []
    outcomes = []
    
    print(f"Running k={k} ({runs_per_k} runs)...")
    
    for run in range(1, runs_per_k + 1):
        log_file_path = os.path.join(output_dir, f"k{k}_run{run}.txt")
        
        base_cmd = ["/usr/bin/time", "-v", "cbmc", c_file]
        if function is not None:
            base_cmd += ["--function", function]
        if opt == "--no-opt":
            base_cmd += ["--no-simplify", "--no-propagation"]
        cmd = base_cmd + ["--unwind", str(k), "--unwinding-assertions", "--bounds-check"]

        with open(log_file_path, "w") as log_file:
            proc = subprocess.Popen(cmd, stdout=log_file, stderr=subprocess.STDOUT)
            try:
                proc.wait(timeout=300)
            except subprocess.TimeoutExpired:
                proc.send_signal(signal.SIGINT)
                try:
                    proc.wait(timeout=5) # Only give it 5 seconds to finish flushing!
                except subprocess.TimeoutExpired:
                    print(f"  [FORCE KILL] Process refused to yield. Terminating hard.")
                    proc.kill()  # Issues SIGKILL (-9) which cannot be ignored by /usr/bin/time or CBMC
                    proc.wait()  # Cleans up zombie process tracking immediately
                timeout = True
                print(f"  [TIMEOUT] Run {run} surpassed 300s. Interrupted safely; RAM preserved.")

        # Read and parse runtime parameters along with target structural solver constraints
        with open(log_file_path, "r") as log_file:
            content = log_file.read()
            
            time_match = re.search(r"User time \(seconds\):\s+([\d.]+)", content)
            mem_match = re.search(r"Maximum resident set size \(kbytes\):\s+(\d+)", content)
            
            # Extract standard CBMC outcome and instance details
            sat_vars_match = re.search(r"(\d+) variables", content)
            sat_clauses_match = re.search(r"(\d+) clauses", content)
            
            if "VERIFICATION FAILED" in content:
                outcomes.append("FAILURE")
            elif "VERIFICATION SUCCESSFUL" in content:
                outcomes.append("SUCCESS")
            else:
                outcomes.append("UNKNOWN")
            
            if time_match and mem_match:
                times.append(float(time_match.group(1)))
                mems.append(float(mem_match.group(1)) / 1024) 
                variables_runs.append(int(sat_vars_match.group(1)) if sat_vars_match else 0)
                clauses_runs.append(int(sat_clauses_match.group(1)) if sat_clauses_match else 0)
            else:
                print(f"  Warning: Metrics unparseable for k={k}, run {run}")
                
        if timeout:
            break

    # Calculate statistics across execution iterations
    try:
        med_time = statistics.median(times)
        med_mem = statistics.median(mems)
        med_var = int(statistics.median(variables_runs)) if variables_runs else 0
        med_clause = int(statistics.median(clauses_runs)) if clauses_runs else 0
        final_outcome = max(set(outcomes), key=outcomes.count) if outcomes else "FAILURE"

        plot_data["k"].append(k)
        plot_data["outcome"].append(final_outcome)
        plot_data["time"].append(med_time)
        plot_data["memory"].append(med_mem)
        plot_data["variables"].append(med_var)
        plot_data["clauses"].append(med_clause)
    except statistics.StatisticsError:
        pass
    
    if timeout:
        break

# 3. Export Data to CSV
csv_path = os.path.join(output_dir, "summary_results.csv")
with open(csv_path, mode="w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["k_value", "Outcome", "Avg_Time_Sec", "Avg_Mem_MB", "Variables", "Clauses"])
    for i in range(len(plot_data["k"])):
        writer.writerow([plot_data["k"][i], plot_data["outcome"][i], plot_data["time"][i], plot_data["memory"][i], plot_data["variables"][i], plot_data["clauses"][i]])

print(f"Data saved to {csv_path}")

# 4. Generate and Save Graph (Charts remain clean with only Time & Memory)
fig, ax1 = plt.subplots(figsize=(8, 5))

color = 'tab:blue'
ax1.set_xlabel('Unwind Parameter (k)')
ax1.set_ylabel('Execution Time (seconds)', color=color)
ax1.plot(plot_data["k"], plot_data["time"], marker='o', color=color, linewidth=2)
ax1.tick_params(axis='y', labelcolor=color)

ax2 = ax1.twinx()
color = 'tab:red'
ax2.set_ylabel('Max Memory Usage (MB)', color=color)
ax2.plot(plot_data["k"], plot_data["memory"], marker='s', linestyle='--', color=color, linewidth=2)
ax2.tick_params(axis='y', labelcolor=color)

plt.title(f'CBMC Performance Scaling: {basename}')
fig.tight_layout()

graph_path = os.path.join(output_dir, "performance_chart.png")
plt.savefig(graph_path, dpi=300)
print(f"Graph successfully generated at {graph_path}")

# Export directly to your exact specified format
table_path = os.path.join(output_dir, f"{basename}_results.tex")
export_to_latex_table(plot_data, table_path, basename)
print(f"LaTeX table generated at {table_path}")