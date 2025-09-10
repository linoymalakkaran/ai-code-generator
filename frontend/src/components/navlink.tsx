import React, { forwardRef } from "react";
import styles from "./navlink.module.scss";

interface NavLinkProps {
  href: string;
  reload?: boolean;
  className?: string;
  children: React.ReactNode;
  newWindow?: boolean;
  onClick?: (e: React.MouseEvent<HTMLAnchorElement>) => void;
  active?: boolean;
}

const NavLink = forwardRef<HTMLAnchorElement, NavLinkProps>(
  (
    {
      href,
      reload,
      className,
      children,
      newWindow = false,
      onClick,
      active = false,
    },
    ref
  ) => {
    const extraProps = {
      ...(newWindow && { target: "_blank" }),
    };

    const linkClassName = `${styles.navLink} ${active ? styles.active : ''} ${className || ''}`.trim();

    if (onClick || reload || href.startsWith("http")) {
      return (
        <a
          ref={ref}
          href={href}
          className={linkClassName}
          {...extraProps}
          onClick={onClick}
        >
          {children}
        </a>
      );
    }

    return (
      <a
        ref={ref}
        href={href}
        className={linkClassName}
        {...extraProps}
      >
        {children}
      </a>
    );
  }
);

NavLink.displayName = "NavLink";

export default NavLink;
