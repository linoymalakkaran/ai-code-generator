import NavLink from "../navlink";
import styles from "./item.module.scss";

interface NavbarItemProps {
  label: string;
  href: string;
  onClick?: () => void;
  isActive?: boolean;
}

const NavbarItem: React.FC<NavbarItemProps> = ({
  label,
  href,
  onClick,
  isActive,
}) => {
  const handleOnClick = (e: React.MouseEvent<HTMLAnchorElement>) => {
    e.preventDefault();
    console.log("clicked");
    if (onClick) {
      onClick();
    }
  };

  return (
    <NavLink
      href={href || ""}
      className={`${styles.styledLink} ${isActive ? styles.isActive : ''}`}
      onClick={onClick && handleOnClick}
    >
      {label}
    </NavLink>
  );
};

export default NavbarItem;
