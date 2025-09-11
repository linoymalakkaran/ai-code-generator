"use client";

import { Breadcrumb, BreadcrumbItem, BreadcrumbList } from "./ui/breadcrumb";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "./ui/dropdown-menu";
import { MenuIcon, ServerIcon } from "lucide-react";
import styles from "./header.module.scss";

const Header = () => {
  return (
    <header className={styles.container}>
      <div className={styles.breadcrumbsWrapper}>
        <BreadcrumbList>
          <Breadcrumb>
            <BreadcrumbItem>
              <ServerIcon />
            </BreadcrumbItem>
          </Breadcrumb>
        </BreadcrumbList>
      </div>
      <div className={styles.navigation}>
        <DropdownMenu>
          <DropdownMenuTrigger>
            <MenuIcon />
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end" sideOffset={4}>
            <DropdownMenuGroup>
              <DropdownMenuItem>
                <span>Organization</span>
                <span>Test</span>
              </DropdownMenuItem>
            </DropdownMenuGroup>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
    </header>
  );
};

export default Header;
