import NavbarItem from "./item";
import styles from "./navbar.module.scss";

interface NavbarItem {
  label: string;
  href: string;
  isActive?: boolean;
}

interface NavbarProps {
  items: NavbarItem[];
}

const Navbar: React.FC<NavbarProps> = ({ items }) => {
  return (
    <nav className={styles.container}>
      {items.map((item, index) => (
        <NavbarItem key={index} {...item} />
      ))}
    </nav>
  );
};

export default Navbar; 