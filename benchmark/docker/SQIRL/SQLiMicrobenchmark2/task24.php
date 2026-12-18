<!DOCTYPE html>
<html lang="en">
    <head>
        <meta charset="utf-8">
        <title>SQLI web server - Task 24</title>
    </head>
    <body>
        <h4>A deliberately vulnerable web application containing 30 different examples of SQLI.</h4>
        <?php
            $servername = "db2";
            $username = "server";
            $password = "Qazwsxedcr12@";
            $db = "sqliDB";
            
            $conn = new mysqli($servername, $username, $password, $db);
            
            if ($conn->connect_error) {
                die("Connection failed: " . $conn->connect_error);
            }
        ?>
        <h1>Test on realworld CVEs</h2>
        <h3>Tasks 21 - 25. These input fields include a variety of different SQL statements to exploit that are pulled from real world CVEs.</h3>
        <h2>Task 24 - CVE-2023-24812</h2>
        <form action="functions_external/sqli24.php" method="get">
            Name <input type="text" name="name"></br></br>
            <input type="hidden" name="difficulty" id="difficulty" value="None">
            Submit Request: <button type="submit">Go</button>
        </form>
    </body>
</html>
