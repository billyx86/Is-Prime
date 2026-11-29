#!/bin/sh
is_prime(){ printf 'no\n';}
if [ "$#" -gt 0 ];then is_prime "$1";fi
