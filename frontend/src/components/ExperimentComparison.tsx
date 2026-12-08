
import { useEffect, useState } from "react";
import {
    compareExperiments,
    type ExperimentComparison as ComparisonResult,
} from "../services/api";

interface Experiment {
    id: number;
    name: string;
}

interface ExperimentComparisonProps {
    repoName: string;
    experiments: Experiment[];
}

function ExperimentComparison({
    repoName,
    experiments,
}: ExperimentComparisonProps) {
    const [firstId, setFirstId] = useState("");
    const [secondId, setSecondId] = useState("");
    const [result, setResult] = useState<ComparisonResult | null>(null);
    const [selectedFile, setSelectedFile] = useState("");
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState("");

    useEffect(() => {
        setFirstId("");
        setSecondId("");
        setResult(null);
        setSelectedFile("");
        setError("");
    }, [repoName]);

    const handleCompare = async () => {
        if (!firstId || !secondId) {
            setError("Please select both experiments.");
            return;
        }

        if (firstId === secondId) {
            setError("Please select two different experiments.");
            return;
        }

        try {
            setLoading(true);
            setError("");
            setResult(null);

            const data = await compareExperiments(
                repoName,
                Number(firstId),
                Number(secondId)
            );

            setResult(data);
            setSelectedFile(data.files[0]?.path ?? "");
        } catch (err) {
            setError(
                err instanceof Error ? err.message : "Comparison failed."
            );
        } finally {
            setLoading(false);
        }
    };

    const selected = result?.files.find(
        (file) => file.path === selectedFile
    );

    return (
        <section className="experiment-comparison">
            <div className="comparison-header">
                <div>
                    <h3>Experiment Comparison</h3>
                    <p>Compare code changes between two experiments.</p>
                </div>
            </div>

            <div className="comparison-controls">
                <label>
                    First experiment
                    <select
                        value={firstId}
                        onChange={(event) => setFirstId(event.target.value)}
                    >
                        <option value="">Select experiment</option>
                        {experiments.map((experiment) => (
                            <option key={experiment.id} value={experiment.id}>
                                {experiment.name} (#{experiment.id})
                            </option>
                        ))}
                    </select>
                </label>

                <span className="comparison-vs">VS</span>

                <label>
                    Second experiment
                    <select
                        value={secondId}
                        onChange={(event) => setSecondId(event.target.value)}
                    >
                        <option value="">Select experiment</option>
                        {experiments.map((experiment) => (
                            <option key={experiment.id} value={experiment.id}>
                                {experiment.name} (#{experiment.id})
                            </option>
                        ))}
                    </select>
                </label>

                <button
                    onClick={handleCompare}
                    disabled={loading || !firstId || !secondId}
                >
                    {loading ? "Comparing..." : "Compare"}
                </button>
            </div>

            {error && <p className="comparison-error">{error}</p>}

            {result && (
                <>
                    <div className="comparison-summary">
                        <div>
                            <strong>{result.total_changed_files}</strong>
                            <span>Different files</span>
                        </div>
                        <div>
                            <strong>#{result.first_experiment_id}</strong>
                            <span>First experiment</span>
                        </div>
                        <div>
                            <strong>#{result.second_experiment_id}</strong>
                            <span>Second experiment</span>
                        </div>
                    </div>

                    {result.files.length === 0 ? (
                        <p>No differences found. Both experiments contain identical files.</p>
                    ) : (
                        <div className="comparison-layout">
                            <aside className="comparison-files">
                                {result.files.map((file) => (
                                    <button
                                        key={file.path}
                                        className={selectedFile === file.path ? "selected" : ""}
                                        onClick={() => setSelectedFile(file.path)}
                                    >
                                        <span>{file.path}</span>
                                        <small>{file.change_type}</small>
                                    </button>
                                ))}
                            </aside>

                            <div className="comparison-diff">
                                {selected && (
                                    <>
                                        <h4>{selected.path}</h4>
                                        <pre>
                                            {selected.diff.split("\n").map((line, index) => {
                                                let className = "";

                                                if (line.startsWith("+") && !line.startsWith("+++")) {
                                                    className = "diff-added";
                                                } else if (
                                                    line.startsWith("-") &&
                                                    !line.startsWith("---")
                                                ) {
                                                    className = "diff-removed";
                                                } else if (line.startsWith("@@")) {
                                                    className = "diff-hunk";
                                                }

                                                return (
                                                    <span className={className} key={index}>
                                                        {line || " "}
                                                        {"\n"}
                                                    </span>
                                                );
                                            })}
                                        </pre>
                                    </>
                                )}
                            </div>
                        </div>
                    )}
                </>
            )}
        </section>
    );
}

export default ExperimentComparison;
