<?php
define('DB_SERVER','localhost');
define('DB_USER','hms1');
define('DB_PASS' ,'123456');
define('DB_NAME', 'hms1');
$con = mysqli_connect(DB_SERVER,DB_USER,DB_PASS,DB_NAME);
// Check connection
if (mysqli_connect_errno())
{
 echo "Failed to connect to MySQL: " . mysqli_connect_error();
}
?>