
import { useEffect, useState } from "react";
import {
    getExperimentDiff,
    type ExperimentDiff,
    type ExperimentDiffFile,
} from "../services/api";

interface ExperimentDiffViewerProps {
    repoName: string;
    experimentId: number;
}

function ExperimentDiffViewer({
    repoName,
    experimentId,
}: ExperimentDiffViewerProps) {
    const [result, setResult] = useState<ExperimentDiff | null>(null);
    const [selectedFile, setSelectedFile] =
        useState<ExperimentDiffFile | null>(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");

    useEffect(() => {
        let cancelled = false;

        const loadDiff = async () => {
            try {
                setLoading(true);
                setError("");

                const data = await getExperimentDiff(repoName, experimentId);

                if (!cancelled) {
                    setResult(data);
                    setSelectedFile(data.files[0] ?? null);
                }
            } catch (err) {
                if (!cancelled) {
                    setError(
                        err instanceof Error ? err.message : "Unable to load diff."
                    );
                }
            } finally {
                if (!cancelled) {
                    setLoading(false);
                }
            }
        };

        loadDiff();

        return () => {
            cancelled = true;
        };
    }, [repoName, experimentId]);

    if (loading) return <p>Loading experiment changes...</p>;
    if (error) return <p role="alert">{error}</p>;
    if (!result || result.files.length === 0) {
        return <p>No changes found in this experiment.</p>;
    }

    return (
        <section className="experiment-diff">
            <div className="experiment-diff-header">
                <div>
                    <h3>Code Changes</h3>
                    <p>{result.total_changed_files} changed files</p>
                </div>
                <span>{result.branch}</span>
            </div>

            <div className="experiment-diff-layout">
                <aside className="experiment-diff-files">
                    {result.files.map((file) => (
                        <button
                            key={file.path}
                            className={
                                selectedFile?.path === file.path ? "selected" : ""
                            }
                            onClick={() => setSelectedFile(file)}
                        >
                            <span>{file.path}</span>
                            <small>
                                {file.is_new_file
                                    ? "Added"
                                    : file.is_deleted_file
                                        ? "Deleted"
                                        : file.is_renamed_file
                                            ? "Renamed"
                                            : "Modified"}
                            </small>
                        </button>
                    ))}
                </aside>

                <div className="experiment-diff-content">
                    {selectedFile && (
                        <>
                            <h4>{selectedFile.path}</h4>
                            <pre>
                                {selectedFile.diff.split("\n").map((line, index) => {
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
        </section>
    );
}

export default ExperimentDiffViewer;
