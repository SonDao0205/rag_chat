import { useState } from "react";
import { useHandleSessionError } from "../auth/useHandleSessionError";
import { putFeedback, type FeedbackRating } from "./api";
import { messageForFeedbackError } from "./messages";

const OPTIONS: { rating: FeedbackRating; label: string; icon: string }[] = [
  { rating: "helpful", label: "Hữu ích", icon: "thumb_up" },
  { rating: "not_helpful", label: "Chưa hữu ích", icon: "thumb_down" },
];

// Đánh giá câu trả lời. PUT idempotent nên đổi ý chỉ là gửi lại giá trị mới;
// lỗi thì trả về lựa chọn trước đó và báo ngay dưới nút.
export function FeedbackButtons({ answerId }: { answerId: string }) {
  const handleSessionError = useHandleSessionError();
  const [rating, setRating] = useState<FeedbackRating | null>(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const choose = async (next: FeedbackRating) => {
    if (saving || next === rating) {
      return;
    }
    setSaving(true);
    setError(null);
    try {
      await putFeedback(answerId, next);
      setRating(next);
    } catch (caught) {
      if (!handleSessionError(caught)) {
        setError(messageForFeedbackError(caught));
      }
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="flex flex-col gap-gutter-xs">
      <div className="flex items-center gap-gutter-xs" role="group" aria-label="Đánh giá câu trả lời">
        {OPTIONS.map((option) => {
          const selected = rating === option.rating;
          return (
            <button
              key={option.rating}
              type="button"
              aria-label={option.label}
              title={option.label}
              aria-pressed={selected}
              disabled={saving}
              onClick={() => void choose(option.rating)}
              className={
                "w-8 h-8 rounded-full inline-flex items-center justify-center border transition-colors duration-state-change disabled:opacity-50 " +
                (selected
                  ? "bg-light-secondary-container text-light-on-secondary-container border-transparent"
                  : "border-light-outline-variant text-light-on-surface-variant hover:bg-light-surface-container")
              }
            >
              <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                {option.icon}
              </span>
            </button>
          );
        })}
        {rating !== null && !error && (
          <span role="status" className="font-body text-body-sm text-light-on-surface-variant">
            Đã ghi nhận đánh giá của bạn.
          </span>
        )}
      </div>
      {error !== null && (
        <p role="alert" className="font-body text-body-sm text-light-error">
          {error}
        </p>
      )}
    </div>
  );
}
