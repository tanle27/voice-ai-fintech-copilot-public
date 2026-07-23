import type { ButtonHTMLAttributes, HTMLAttributes, ReactNode } from "react";

type Tone =
  | "default"
  | "accent"
  | "success"
  | "warning"
  | "danger"
  | "neutral";

function classes(...values: Array<string | false | null | undefined>) {
  return values.filter(Boolean).join(" ");
}

export function Button({
  className,
  children,
  variant = "primary",
  size = "md",
  type = "button",
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "ghost";
  size?: "sm" | "md" | "lg";
}) {
  return (
    <button
      className={classes("ui-button", `ui-button--${variant}`, `ui-button--${size}`, className)}
      type={type}
      {...props}
    >
      {children}
    </button>
  );
}

export function Card({
  className,
  children,
  tone = "default",
  ...props
}: HTMLAttributes<HTMLDivElement> & {
  tone?: Tone;
}) {
  return (
    <div className={classes("ui-card", `ui-card--${tone}`, className)} {...props}>
      {children}
    </div>
  );
}

export function Badge({
  className,
  children,
  tone = "neutral",
  ...props
}: HTMLAttributes<HTMLSpanElement> & {
  tone?: Tone;
}) {
  return (
    <span className={classes("ui-badge", `ui-badge--${tone}`, className)} {...props}>
      {children}
    </span>
  );
}

export function Alert({
  className,
  children,
  title,
  tone = "warning",
  ...props
}: HTMLAttributes<HTMLDivElement> & {
  title?: string;
  tone?: Exclude<Tone, "default">;
}) {
  return (
    <div className={classes("ui-alert", `ui-alert--${tone}`, className)} role="alert" {...props}>
      {title ? <strong className="ui-alert__title">{title}</strong> : null}
      <div className="ui-alert__content">{children}</div>
    </div>
  );
}

export function StatusIndicator({
  label,
  value,
  tone = "neutral",
  className,
}: {
  label: string;
  value: string;
  tone?: Tone;
  className?: string;
}) {
  return (
    <div className={classes("ui-status", `ui-status--${tone}`, className)}>
      <span className="ui-status__label">{label}</span>
      <strong className="ui-status__value">{value}</strong>
    </div>
  );
}

export function PageHeader({
  eyebrow,
  title,
  description,
  aside,
  className,
}: {
  eyebrow?: string;
  title: string;
  description?: string;
  aside?: ReactNode;
  className?: string;
}) {
  return (
    <header className={classes("ui-page-header", className)}>
      <div className="ui-page-header__body">
        {eyebrow ? <p className="ui-page-header__eyebrow">{eyebrow}</p> : null}
        <h1 className="ui-page-header__title">{title}</h1>
        {description ? <p className="ui-page-header__description">{description}</p> : null}
      </div>
      {aside ? <div className="ui-page-header__aside">{aside}</div> : null}
    </header>
  );
}

export function EmptyState({
  title,
  description,
  action,
  className,
}: {
  title: string;
  description?: string;
  action?: ReactNode;
  className?: string;
}) {
  return (
    <div className={classes("ui-empty-state", className)}>
      <strong className="ui-empty-state__title">{title}</strong>
      {description ? <p className="ui-empty-state__description">{description}</p> : null}
      {action ? <div className="ui-empty-state__action">{action}</div> : null}
    </div>
  );
}

export function LoadingState({
  title,
  description,
  className,
}: {
  title: string;
  description?: string;
  className?: string;
}) {
  return (
    <div className={classes("ui-loading-state", className)} aria-live="polite" aria-busy="true">
      <span className="ui-loading-state__dots" aria-hidden="true">
        <span />
        <span />
        <span />
      </span>
      <strong className="ui-loading-state__title">{title}</strong>
      {description ? <p className="ui-loading-state__description">{description}</p> : null}
    </div>
  );
}

export function ErrorState({
  title,
  description,
  action,
  className,
}: {
  title: string;
  description?: string;
  action?: ReactNode;
  className?: string;
}) {
  return (
    <div className={classes("ui-error-state", className)} role="alert">
      <strong className="ui-error-state__title">{title}</strong>
      {description ? <p className="ui-error-state__description">{description}</p> : null}
      {action ? <div className="ui-error-state__action">{action}</div> : null}
    </div>
  );
}

export function Drawer({
  title,
  summary,
  children,
  defaultOpen = false,
  className,
}: {
  title: string;
  summary?: string;
  children: ReactNode;
  defaultOpen?: boolean;
  className?: string;
}) {
  return (
    <details className={classes("ui-drawer", className)} open={defaultOpen}>
      <summary className="ui-drawer__summary" aria-label={title}>
        <span>{title}</span>
        {summary ? <small>{summary}</small> : null}
      </summary>
      <div className="ui-drawer__content">{children}</div>
    </details>
  );
}

export function TranscriptMessage({
  role,
  label,
  children,
  className,
}: {
  role: "assistant" | "user" | "system";
  label: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <article className={classes("ui-transcript-message", `ui-transcript-message--${role}`, className)}>
      <span className="ui-transcript-message__label">{label}</span>
      <div className="ui-transcript-message__body">{children}</div>
    </article>
  );
}
