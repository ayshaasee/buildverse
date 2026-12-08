
import { useEffect, useState } from "react";
import {
    compareExperimentValidations,
    type ValidationComparison as ComparisonResult,
} from "../services/api";

interface ValidationComparisonProps {
    projectId: number;
    firstExperimentId: number;
    secondExperimentId: number;
}

function ValidationComparison({
    projectId,
    firstExperimentId,
    secondExperimentId,
}: ValidationComparisonProps) {
    const [result, setResult] = useState<ComparisonResult | null>(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");

    useEffect(() => {
        let cancelled = false;

        const loadComparison = async () => {
            try {
                setLoading(true);
                setError("");

                const data = await compareExperimentValidations(
                    projectId,
                    firstExperimentId,
                    secondExperimentId
                );

                if (!cancelled) {
                    setResult(data);
                }
            } catch (err) {
                if (!cancelled) {
                    setError(
                        err instanceof Error
                            ? err.message
                            : "Unable to compare validations."
                    );
                }
            } finally {
                if (!cancelled) {
                    setLoading(false);
                }
            }
        };

        loadComparison();

        return () => {
            cancelled = true;
        };
    }, [projectId, firstExperimentId, secondExperimentId]);

    if (loading) return <p>Loading validation comparison...</p>;
    if (error) return <p role="alert">{error}</p>;
    if (!result) return null;

    const first = result.firstValidation;
    const second = result.secondValidation;

    const getDuration = (milliseconds: number | null) => {
        if (milliseconds === null) return "Unavailable";
        return `${(milliseconds / 1000).toFixed(1)} sec`;
    };

    const metrics = [
        { label: "Status", getValue: (v: typeof first) => v?.status ?? "Not validated" },
        { label: "Total tests", getValue: (v: typeof first) => v?.totalTests ?? "—" },
        { label: "Failures", getValue: (v: typeof first) => v?.failures ?? "—" },
        { label: "Errors", getValue: (v: typeof first) => v?.errors ?? "—" },
        { label: "Skipped", getValue: (v: typeof first) => v?.skipped ?? "—" },
        { label: "Build duration", getValue: (v: typeof first) => getDuration(v?.durationMillis ?? null) },
    ];

    const firstPassed =
        first?.status === "PASSED" && first.failures === 0 && first.errors === 0;

    const secondPassed =
        second?.status === "PASSED" && second.failures === 0 && second.errors === 0;

    let winner = "No clear result";

    if (firstPassed && !secondPassed) {
        winner = `Experiment ${result.firstExperimentId}`;
    } else if (secondPassed && !firstPassed) {
        winner = `Experiment ${result.secondExperimentId}`;
    } else if (firstPassed && secondPassed) {
        winner = "Both experiments passed";
    }

    return (
        <section className="validation-comparison">
            <div className="validation-comparison-header">
                <div>
                    <h3>Validation Comparison</h3>
                    <p>Compare test execution results between experiments.</p>
                </div>
            </div>

            <div className="validation-comparison-grid">
                <div className="validation-experiment-card">
                    <span>Experiment {result.firstExperimentId}</span>
                    <strong className={firstPassed ? "validation-passed" : ""}>
                        {first?.status ?? "NOT VALIDATED"}
                    </strong>
                </div>

                <div className="validation-experiment-card">
                    <span>Experiment {result.secondExperimentId}</span>
                    <strong className={secondPassed ? "validation-passed" : ""}>
                        {second?.status ?? "NOT VALIDATED"}
                    </strong>
                </div>
            </div>

            <div className="validation-metrics">
                <div className="validation-metrics-header">
                    <span>Metric</span>
                    <span>Experiment {result.firstExperimentId}</span>
                    <span>Experiment {result.secondExperimentId}</span>
                </div>

                {metrics.map((metric) => (
                    <div className="validation-metric-row" key={metric.label}>
                        <span>{metric.label}</span>
                        <strong>{metric.getValue(first)}</strong>
                        <strong>{metric.getValue(second)}</strong>
                    </div>
                ))}
            </div>

            <div className="validation-comparison-result">
                <span>Validation assessment</span>
                <strong>{winner}</strong>
                <p>
                    This assessment is based on recorded validation status,
                    failures and errors. It does not determine overall code quality.
                </p>
            </div>
        </section>
    );
}

export default ValidationComparison;
