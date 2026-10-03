terraform {
  required_version = ">= 1.6"
  required_providers {
    oci = {
      source  = "oracle/oci"
      version = "~> 6.0"
    }
  }
}

provider "oci" {
  tenancy_ocid     = var.tenancy_ocid
  user_ocid        = var.user_ocid
  fingerprint      = var.fingerprint
  private_key_path = var.private_key_path
  region           = var.region
}

# everything here fits in the always free tier: 1 ampere A1 vm (1 ocpu, 6gb), 1 vcn, 1 public ip

resource "oci_core_vcn" "hp" {
  compartment_id = var.compartment_ocid
  cidr_blocks    = ["10.42.0.0/16"]
  display_name   = "honeypot"
  dns_label      = "honeypot"
}

resource "oci_core_internet_gateway" "hp" {
  compartment_id = var.compartment_ocid
  vcn_id         = oci_core_vcn.hp.id
  display_name   = "honeypot-igw"
}

resource "oci_core_route_table" "hp" {
  compartment_id = var.compartment_ocid
  vcn_id         = oci_core_vcn.hp.id
  route_rules {
    destination       = "0.0.0.0/0"
    network_entity_id = oci_core_internet_gateway.hp.id
  }
}

resource "oci_core_security_list" "hp" {
  compartment_id = var.compartment_ocid
  vcn_id         = oci_core_vcn.hp.id
  display_name   = "honeypot"

  egress_security_rules {
    destination = "0.0.0.0/0"
    protocol    = "all"
  }

  # the bait: open to the whole internet
  dynamic "ingress_security_rules" {
    for_each = [22, 80]
    content {
      protocol = "6"
      source   = "0.0.0.0/0"
      tcp_options {
        min = ingress_security_rules.value
        max = ingress_security_rules.value
      }
    }
  }

  # the real door: only from my ip
  ingress_security_rules {
    protocol = "6"
    source   = var.admin_cidr
    tcp_options {
      min = 22222
      max = 22222
    }
  }
}

