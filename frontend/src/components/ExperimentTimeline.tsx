
import {
    Activity,
    CheckCircle2,
    XCircle,
    RotateCcw,
    GitBranch,
    FileCode,
    Clock
} from "lucide-react";

import type { ExperimentEvent } from "../services/api";

interface Props {
    events: ExperimentEvent[];
}

const eventIcons: Record<string, typeof Activity> = {
    CREATED: GitBranch,
    VALIDATED: CheckCircle2,
    VALIDATION_FAILED: XCircle,
    APPROVED: CheckCircle2,
    REJECTED: XCircle,
    RESET: RotateCcw,
    PATCH_EXPORTED: FileCode,
    CODE_GENERATED: FileCode
};

export default function ExperimentTimeline({ events }: Props) {
    if (events.length === 0) {
        return (
            <div className="timeline-empty">
                <Clock size={24} />
                <p>No activity recorded yet.</p>
            </div>
        );
    }

    return (
        <div className="experiment-timeline">
            {events.map((event) => {
                const Icon = eventIcons[event.eventType] || Activity;

                return (
                    <div className="timeline-event" key={event.id}>
                        <div className="timeline-icon">
                            <Icon size={18} />
                        </div>

                        <div className="timeline-content">
                            <div className="timeline-header">
                                <h4>{event.description}</h4>
                                <span>
                                    {new Date(
                                        event.createdAt
                                    ).toLocaleString()}
                                </span>
                            </div>

                            <span className="timeline-event-type">
                                {event.eventType.replaceAll("_", " ")}
                            </span>

                            {event.details && (
                                <p>{event.details}</p>
                            )}
                        </div>
                    </div>
                );
            })}
        </div>
    );
}
